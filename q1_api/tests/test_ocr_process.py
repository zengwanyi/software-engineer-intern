from threading import Event

from fastapi.testclient import TestClient

from app.main import app

import httpx

from app.batches import process_pending_cases


def test_process_returns_while_ocr_is_still_running(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))

    ocr_started = Event()
    allow_ocr_to_finish = Event()
    ocr_timed_out = Event()

    def fake_parse(case_id, image_ref):
        ocr_started.set()
        if not allow_ocr_to_finish.wait(timeout=5):
            ocr_timed_out.set()
            raise TimeoutError("Test did not release the OCR worker")
        return {
            "id_number": "TEST-ID-000001",
            "full_name": "Alice",
            "dob": "1961-02-02",
            "issue_date": "2021-02-02",
            "confidence": 0.94,
        }

    monkeypatch.setattr("app.ocr.parse_image", fake_parse)

    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Alice,TEST-ID-000001,1961-02-02,2021-02-02,scan1.jpg\n"
    )

    with TestClient(app) as client:
        uploaded = client.post(
            "/api/batches",
            files={"file": ("applications.csv", csv_content, "text/csv")},
        )
        assert uploaded.status_code == 201, uploaded.text
        batch_url = f"/api/batches/{uploaded.json()['batch_id']}"

        try:
            response = client.post(f"{batch_url}/process")
            assert response.status_code == 202, response.text
            assert ocr_started.wait(timeout=2), "OCR worker did not start"

            progress = client.get(batch_url)
            assert progress.status_code == 200, progress.text
            assert progress.json()["status_counts"].get("ocr_done", 0) == 0
            assert not ocr_timed_out.is_set(), "API waited for OCR to finish"
        finally:
            allow_ocr_to_finish.set()

def test_unreadable_scan_records_reason_and_continues(tmp_path, monkeypatch):
    db_path = tmp_path / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    calls = []
    reason = "cannot read identity-card fields (scan quality)"

    def fake_parse(case_id, image_ref):
        calls.append(image_ref)
        if image_ref == "badscan.jpg":
            request = httpx.Request("POST", "http://ocr.test/ocr/parse")
            response = httpx.Response(422, json={"error": reason}, request=request)
            response.raise_for_status()

        return {
            "id_number": "TEST-ID-000002",
            "full_name": "Bob",
            "dob": "1962-03-03",
            "issue_date": "2022-03-03",
            "confidence": 0.94,
        }

    monkeypatch.setattr("app.ocr.parse_image", fake_parse)
    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Alice,TEST-ID-000001,1961-02-02,2021-02-02,badscan.jpg\n"
        "APPL-002,Bob,TEST-ID-000002,1962-03-03,2022-03-03,good.jpg\n"
    )

    with TestClient(app) as client:
        upload = client.post(
            "/api/batches",
            files={"file": ("applications.csv", csv_content, "text/csv")},
        )
        assert upload.status_code == 201, upload.text
        batch_id = upload.json()["batch_id"]

        process_pending_cases(str(db_path), batch_id)

        listing = client.get(f"/api/batches/{batch_id}/cases")
        assert listing.status_code == 200, listing.text
        first, second = listing.json()["items"]
        assert first["status"] == "ocr_failed"
        assert first["ocr_error"] == reason
        assert second["status"] == "ocr_done"
        assert calls == ["badscan.jpg", "good.jpg"]

def test_ocr_retries_500_then_timeout_then_succeeds(monkeypatch):
    from app import ocr

    attempts = []
    delays = []
    expected = {"full_name": "Alice", "confidence": 0.94}

    def fake_parse(case_id, image_ref):
        attempts.append((case_id, image_ref))
        request = httpx.Request("POST", "http://ocr.test/ocr/parse")

        if len(attempts) == 1:
            httpx.Response(500, request=request).raise_for_status()
        if len(attempts) == 2:
            raise httpx.ReadTimeout("OCR read timed out", request=request)
        return expected

    monkeypatch.setattr(ocr, "parse_image", fake_parse)

    result = ocr.parse_with_retry("APPL-001", "scan.jpg", sleep=delays.append)

    assert result == expected
    assert attempts == [("APPL-001", "scan.jpg")] * 3
    assert delays == [0.5, 1.0]


def test_ocr_stops_after_three_timeouts(monkeypatch):
    import pytest
    from app import ocr

    attempts = []
    delays = []

    def always_times_out(case_id, image_ref):
        attempts.append((case_id, image_ref))
        raise httpx.ReadTimeout("OCR read timed out")

    monkeypatch.setattr(ocr, "parse_image", always_times_out)

    with pytest.raises(httpx.ReadTimeout):
        ocr.parse_with_retry("APPL-002", "scan.jpg", sleep=delays.append)

    assert len(attempts) == 3
    assert delays == [0.5, 1.0]