import csv
import os
import sqlite3
from contextlib import closing
from datetime import date
from io import StringIO
from uuid import uuid4

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi import APIRouter, HTTPException, Query, UploadFile

router = APIRouter()
FIELDS = ("case_ref", "applicant_name", "id_number", "dob", "issue_date", "image_ref")


def validate_row(row, seen):
    for field in FIELDS:
        if not row[field]:
            return f"missing {field}"

    if not row["id_number"].startswith("TEST-ID-"):
        return "id_number must start with TEST-ID-"

    for field in ("dob", "issue_date"):
        value = row[field]
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return f"invalid {field}: expected YYYY-MM-DD"
        if parsed.isoformat() != value:
            return f"invalid {field}: expected YYYY-MM-DD"

    if row["case_ref"] in seen:
        return "duplicate case_ref in this batch"

    return None


@router.post("/api/batches", status_code=201)
def import_batch(file: UploadFile):
    accepted = []
    errors = []
    seen = set()

    try:
        content = file.file.read().decode("utf-8-sig")
        reader = csv.reader(StringIO(content, newline=""), strict=True)
        header = next(reader, [])
        if sorted(header) != sorted(FIELDS):
            raise HTTPException(400, "CSV header must contain: " + ", ".join(FIELDS))

        for values in reader:
            line = reader.line_num
            if len(values) != len(header):
                errors.append({"row": line, "reason": "wrong number of columns"})
                continue

            row = dict(zip(header, (value.strip() for value in values)))
            reason = validate_row(row, seen)
            if reason:
                errors.append({"row": line, "reason": reason})
                continue

            seen.add(row["case_ref"])
            accepted.append(row)
    except (UnicodeDecodeError, csv.Error) as exc:
        raise HTTPException(400, f"Invalid CSV: {exc}") from exc

    batch_id = str(uuid4())
    db_path = os.environ.get("DATABASE_PATH", "applications.sqlite3")
    with closing(sqlite3.connect(db_path)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS batches (
                id TEXT PRIMARY KEY,
                rejected_count INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cases (
                id INTEGER PRIMARY KEY,
                batch_id TEXT NOT NULL REFERENCES batches(id),
                case_ref TEXT NOT NULL,
                applicant_name TEXT NOT NULL,
                id_number TEXT NOT NULL,
                dob TEXT NOT NULL,
                issue_date TEXT NOT NULL,
                image_ref TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                UNIQUE(batch_id, case_ref)
            );
        """)
        with db:
            db.execute(
                "INSERT INTO batches (id, rejected_count) VALUES (?, ?)",
                (batch_id, len(errors)),
            )
            db.executemany(
                """INSERT INTO cases
                   (batch_id, case_ref, applicant_name, id_number, dob, issue_date, image_ref)
                   VALUES (:batch_id, :case_ref, :applicant_name, :id_number,
                           :dob, :issue_date, :image_ref)""",
                [dict(row, batch_id=batch_id) for row in accepted],
            )

    return {
        "batch_id": batch_id,
        "accepted": len(accepted),
        "rejected": len(errors),
        "errors": errors,
    }

@router.get("/api/batches/{batch_id}")
def get_batch(batch_id: str):
    db_path = os.environ.get("DATABASE_PATH", "applications.sqlite3")
    with closing(sqlite3.connect(db_path)) as db:
        # 当前项目在首次导入时建表。首次导入前，任何批次 ID 都应返回 404。
        has_batches = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'batches'"
        ).fetchone()
        if has_batches is None:
            raise HTTPException(404, "Batch not found")

        batch = db.execute(
            "SELECT rejected_count FROM batches WHERE id = ?",
            (batch_id,),
        ).fetchone()
        if batch is None:
            raise HTTPException(404, "Batch not found")

        rows = db.execute(
            """
            SELECT status, COUNT(*)
            FROM cases
            WHERE batch_id = ?
            GROUP BY status
            """,
            (batch_id,),
        ).fetchall()

    status_counts = dict(rows)
    return {
        "batch_id": batch_id,
        "accepted": sum(status_counts.values()),
        "rejected": batch[0],
        "status_counts": status_counts,
    }


@router.get("/api/batches/{batch_id}/cases")
def list_cases(
    batch_id: str,
    status: str | None = None,
    page: int = Query(default=1, ge=1, le=2_147_483_647),
    page_size: int = Query(default=20, ge=1, le=100),
):
    db_path = os.environ.get("DATABASE_PATH", "applications.sqlite3")
    with closing(sqlite3.connect(db_path)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")

        # 首次上传前数据库还没有建表，此时也应返回 404。
        has_batches = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'batches'"
        ).fetchone()
        if has_batches is None:
            raise HTTPException(404, "Batch not found")

        batch = db.execute(
            "SELECT 1 FROM batches WHERE id = ?", (batch_id,)
        ).fetchone()
        if batch is None:
            raise HTTPException(404, "Batch not found")

        where = "WHERE batch_id = ?"
        params = [batch_id]
        if status:
            where += " AND status = ?"
            params.append(status)

        total = db.execute(
            f"SELECT COUNT(*) FROM cases {where}", params
        ).fetchone()[0]

        offset = (page - 1) * page_size
        rows = db.execute(
            f"""SELECT id, case_ref, applicant_name, id_number, dob,
                       issue_date, image_ref, status
                FROM cases {where}
                ORDER BY id
                LIMIT ? OFFSET ?""",
            [*params, page_size, offset],
        ).fetchall()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [dict(row) for row in rows],
    }