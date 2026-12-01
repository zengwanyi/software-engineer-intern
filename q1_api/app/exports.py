import csv
import hashlib
import io
import json
import os
import sqlite3
import time
from contextlib import closing
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from .batches import FIELDS, get_batch

router = APIRouter()


def prepare_export(db, batch_id):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""
            CREATE TABLE IF NOT EXISTS exports (
                id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES batches(id),
                content BLOB NOT NULL, case_count INTEGER NOT NULL, receipt TEXT
            )
        """)
        pending = db.execute(
            "SELECT * FROM exports WHERE batch_id = ? AND receipt IS NULL",
            (batch_id,),
        ).fetchone()
        if pending:
            return pending

        rows = db.execute(
            f"SELECT {', '.join(FIELDS)} FROM cases "
            "WHERE batch_id = ? AND status = 'stage2_approved' ORDER BY id",
            (batch_id,),
        ).fetchall()
        if not rows:
            return None

        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        writer.writerows(rows)
        export_id = str(uuid4())
        db.execute(
            "INSERT INTO exports (id, batch_id, content, case_count) VALUES (?, ?, ?, ?)",
            (export_id, batch_id, stream.getvalue().encode(), len(rows)),
        )
        db.execute(
            "UPDATE cases SET status = 'exported' WHERE batch_id = ? AND status = 'stage2_approved'",
            (batch_id,),
        )
        return db.execute("SELECT * FROM exports WHERE id = ?", (export_id,)).fetchone()


def deliver(export):
    filename = f"export-{export['id']}.csv"
    url = os.environ.get("ONBOARDING_BASE_URL", "http://127.0.0.1:9200").rstrip("/")
    timeout = float(os.environ.get("ONBOARDING_TIMEOUT_SECONDS", "2"))
    with httpx.Client(timeout=timeout, trust_env=False) as client:
        for attempt in range(3):
            try:
                response = client.post(
                    url + "/ingest", content=export["content"],
                    headers={"Idempotency-Key": export["id"], "X-File-Name": filename,
                             "Content-Type": "text/csv"},
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 500:
                    raise HTTPException(502, f"Onboarding rejected export: HTTP {exc.response.status_code}") from exc
            except httpx.TransportError:
                pass
            else:
                receipt = response.json()
                if (receipt.get("idempotency_key") != export["id"]
                        or receipt.get("sha256") != hashlib.sha256(export["content"]).hexdigest()
                        or not receipt.get("delivery_id")):
                    raise HTTPException(502, "Receipt does not match export")
                return receipt
            if attempt < 2:
                time.sleep(0.5 * (attempt + 1))
    raise HTTPException(503, "Delivery pending. Retry this batch export to resume.")


@router.post("/api/batches/{batch_id}/export")
def export_batch(batch_id: str):
    get_batch(batch_id)
    with closing(sqlite3.connect(os.environ.get("DATABASE_PATH", "applications.sqlite3"))) as db:
        db.row_factory = sqlite3.Row
        export = prepare_export(db, batch_id)
        if export is None:
            return Response(status_code=204)
        receipt = deliver(export)
        with db:
            db.execute("UPDATE exports SET receipt = ? WHERE id = ? AND receipt IS NULL",
                       (json.dumps(receipt), export["id"]))
        return {"export_id": export["id"], "case_count": export["case_count"], "receipt": receipt}
