import sqlite3
import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_stage1_review_before_ocr_returns_conflict(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Alice,TEST-ID-000001,1961-02-02,2021-02-02,scan1.jpg\n"
    )

    with TestClient(app) as client:
        upload = client.post(
            "/api/batches",
            files={"file": ("applications.csv", csv_content, "text/csv")},
        )
        assert upload.status_code == 201, upload.text
        batch_id = upload.json()["batch_id"]

        cases_url = f"/api/batches/{batch_id}/cases"
        listing = client.get(cases_url)
        assert listing.status_code == 200, listing.text
        case = listing.json()["items"][0]
        assert case["status"] == "pending"

        review = client.post(
            f"/api/cases/{case['id']}/review",
            json={"stage": 1, "decision": "approve"},
        )
        assert review.status_code == 409, review.text
        assert "pending" in review.json()["detail"]

        updated = client.get(cases_url)
        assert updated.status_code == 200, updated.text
        assert updated.json()["items"][0]["status"] == "pending"


def test_two_stage_approval_rejects_skipped_and_repeated_reviews(tmp_path, monkeypatch):
    db_path = tmp_path / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Alice,TEST-ID-000001,1961-02-02,2021-02-02,scan1.jpg\n"
    )

    with TestClient(app) as client:
        upload = client.post(
            "/api/batches",
            files={"file": ("applications.csv", csv_content, "text/csv")},
        )
        assert upload.status_code == 201, upload.text
        batch_id = upload.json()["batch_id"]

        cases_url = f"/api/batches/{batch_id}/cases"
        listing = client.get(cases_url)
        assert listing.status_code == 200, listing.text
        case_id = listing.json()["items"][0]["id"]
        review_url = f"/api/cases/{case_id}/review"

        db = sqlite3.connect(db_path)
        try:
            with db:
                db.execute(
                    "UPDATE cases SET status = 'ocr_done' WHERE id = ?",
                    (case_id,),
                )
        finally:
            db.close()

        skipped = client.post(review_url, json={"stage": 2, "decision": "approve"})
        assert skipped.status_code == 409, skipped.text

        first = client.post(review_url, json={"stage": 1, "decision": "approve"})
        assert first.status_code == 200, first.text
        assert first.json()["status"] == "stage1_approved"

        repeated = client.post(review_url, json={"stage": 1, "decision": "approve"})
        assert repeated.status_code == 409, repeated.text

        second = client.post(review_url, json={"stage": 2, "decision": "approve"})
        assert second.status_code == 200, second.text
        assert second.json()["status"] == "stage2_approved"

        final = client.get(cases_url)
        assert final.status_code == 200, final.text
        assert final.json()["items"][0]["status"] == "stage2_approved"

@pytest.mark.parametrize("reject_stage", [1, 2])
def test_rejection_is_terminal(tmp_path, monkeypatch, reject_stage):
    db_path = tmp_path / "test.sqlite3"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Alice,TEST-ID-000001,1961-02-02,2021-02-02,scan1.jpg\n"
    )

    with TestClient(app) as client:
        upload = client.post(
            "/api/batches",
            files={"file": ("applications.csv", csv_content, "text/csv")},
        )
        assert upload.status_code == 201, upload.text
        cases_url = f"/api/batches/{upload.json()['batch_id']}/cases"
        listing = client.get(cases_url)
        assert listing.status_code == 200, listing.text
        case_id = listing.json()["items"][0]["id"]
        review_url = f"/api/cases/{case_id}/review"

        # 模拟 OCR 完成，让这条申请具备初审条件。
        db = sqlite3.connect(db_path)
        try:
            with db:
                db.execute(
                    "UPDATE cases SET status = 'ocr_done' WHERE id = ?",
                    (case_id,),
                )
        finally:
            db.close()

        if reject_stage == 2:
            first = client.post(review_url, json={"stage": 1, "decision": "approve"})
            assert first.status_code == 200, first.text

        rejected = client.post(
            review_url, json={"stage": reject_stage, "decision": "reject"}
        )
        expected_status = f"stage{reject_stage}_rejected"
        assert rejected.status_code == 200, rejected.text
        assert rejected.json()["status"] == expected_status

        for stage in (1, 2):
            retry = client.post(review_url, json={"stage": stage, "decision": "approve"})
            assert retry.status_code == 409, retry.text

        final = client.get(cases_url)
        assert final.status_code == 200, final.text
        assert final.json()["items"][0]["status"] == expected_status