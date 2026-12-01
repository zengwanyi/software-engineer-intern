import csv
import importlib.util
import io
import json
import random
import sqlite3
import time
from contextlib import ExitStack, contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import httpx
from fastapi.testclient import TestClient

from app.main import app


@contextmanager
def serve_mock(name, **settings):
    path = Path(__file__).resolve().parents[2] / name / "server.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module._rng = random.Random(7)
    for key, value in settings.items():
        setattr(module, key, value)
    with ThreadingHTTPServer(("127.0.0.1", 0), module.Handler) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def test_export_with_lost_receipt(tmp_path, monkeypatch):
    database = tmp_path / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(database))
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    with ExitStack() as stack:
        ocr = stack.enter_context(serve_mock("mock_ocr", FAIL_RATE=0, HANG_RATE=0))
        onboarding = stack.enter_context(serve_mock(
            "mock_onboarding", FAIL_RATE=0, LOST_RATE=1, LOST_SECONDS=3
        ))
        monkeypatch.setenv("OCR_BASE_URL", ocr)
        monkeypatch.setenv("ONBOARDING_BASE_URL", onboarding)
        monkeypatch.setenv("ONBOARDING_TIMEOUT_SECONDS", "0.5")
        client = stack.enter_context(TestClient(app))
        sample = Path(__file__).resolve().parents[2] / "data/account_applications.csv"
        upload = client.post("/api/batches", files={"file": ("batch.csv", sample.read_bytes())})
        batch = "/api/batches/" + upload.json()["batch_id"]
        assert client.post(batch + "/process").status_code == 202
        deadline = time.monotonic() + 15
        while client.get(batch).json()["status_counts"].get("pending", 0):
            assert time.monotonic() < deadline
            time.sleep(0.05)
        cases = client.get(batch + "/cases?status=ocr_done&page_size=3").json()["items"]

        def review(case, stage, decision):
            response = client.post(f"/api/cases/{case['id']}/review",
                                   json={"stage": stage, "decision": decision})
            assert response.status_code == 200, response.text

        for case in cases:
            review(case, 1, "approve")
        review(cases[0], 2, "approve")
        review(cases[1], 2, "reject")
        for case in (cases[0], cases[2]):
            if case == cases[2]:
                review(case, 2, "approve")
            response = client.post(batch + "/export")
            assert response.status_code == 200, response.text
            result = response.json()
            assert result["case_count"] == 1
            assert result["receipt"]["deduplicated"]
            with sqlite3.connect(database) as db:
                content, receipt = db.execute(
                    "SELECT content, receipt FROM exports WHERE id = ?", (result["export_id"],)
                ).fetchone()
            assert json.loads(receipt) == result["receipt"]
            rows = list(csv.DictReader(io.StringIO(content.decode())))
            assert [row["case_ref"] for row in rows] == [case["case_ref"]]
            assert client.post(batch + "/export").status_code == 204

        with httpx.Client(trust_env=False) as http:
            deliveries = http.get(onboarding + "/debug/deliveries").json()
        assert [r["delivery_id"] for r in deliveries] == ["DLV-0001", "DLV-0002"]
        assert len({r["idempotency_key"] for r in deliveries}) == 2
        assert [r["attempts"] for r in deliveries] == [2, 2]
        assert client.get(batch).json()["status_counts"]["exported"] == 2
