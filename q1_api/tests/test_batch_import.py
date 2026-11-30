from fastapi.testclient import TestClient

from app.main import app


def test_import_reports_missing_name_and_accepts_valid_row(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Test Applicant,TEST-ID-000001,1961-02-02,2021-02-02,scan1.jpg\n"
        "APPL-002,,TEST-ID-000002,1962-03-03,2022-03-03,scan2.jpg\n"
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/batches",
            files={"file": ("applications.csv", csv_content, "text/csv")},
        )
        assert response.status_code == 201, response.text
        batch = response.json()
        assert batch["batch_id"]
        assert batch["accepted"] == 1
        assert batch["rejected"] == 1
        assert len(batch["errors"]) == 1
        assert batch["errors"][0]["row"] == 3
        assert "applicant_name" in batch["errors"][0]["reason"]

        detail = client.get(f"/api/batches/{batch['batch_id']}")
        assert detail.status_code == 200, detail.text
        counts = detail.json()["status_counts"]
        assert counts["pending"] == 1
        assert sum(counts.values()) == 1


def test_list_cases_filters_by_status_and_paginates(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    csv_content = (
        "case_ref,applicant_name,id_number,dob,issue_date,image_ref\n"
        "APPL-001,Alice,TEST-ID-000001,1961-02-02,2021-02-02,scan1.jpg\n"
        "APPL-002,Bob,TEST-ID-000002,1962-03-03,2022-03-03,scan2.jpg\n"
    )

    with TestClient(app) as client:
        upload = client.post(
            "/api/batches",
            files={"file": ("applications.csv", csv_content, "text/csv")},
        )
        assert upload.status_code == 201, upload.text
        batch_id = upload.json()["batch_id"]
        url = f"/api/batches/{batch_id}/cases"

        second_page = client.get(
            url, params={"status": "pending", "page": 2, "page_size": 1}
        )
        assert second_page.status_code == 200, second_page.text
        result = second_page.json()
        assert result["total"] == 2
        assert [case["case_ref"] for case in result["items"]] == ["APPL-002"]

        approved = client.get(url, params={"status": "stage2_approved"})
        assert approved.status_code == 200, approved.text
        assert approved.json()["total"] == 0
        assert approved.json()["items"] == []