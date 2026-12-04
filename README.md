# Securities Account Onboarding API

A Python and FastAPI service that takes a batch of securities account applications from CSV upload through identity extraction, two-stage review, and delivery to an account-opening service. The demo uses synthetic applicant records and mock integrations.

**Stack** · Python, FastAPI, SQLite, Docker Compose, Nginx, pytest

## Workflow

1. **Import applications.** Upload a CSV, validate rows, and report rejected records by row number and reason. Browse accepted cases with status filters and pagination.
2. **Extract identity fields.** Start OCR in the background and track batch progress through the API. Temporary failures get bounded retries with backoff. After an interruption, trigger the batch again to pick up pending cases.
3. **Review cases.** Enforce two sequential approval stages with a state machine. Out-of-order or repeated decisions return HTTP `409`. Rejected cases are excluded from exports.
4. **Deliver approved cases.** Save the export bytes and UUID in the same SQLite transaction as the case status updates. Reuse the UUID as the idempotency key on delivery retries and store the downstream receipt.

## Run the demo

With Docker Compose, curl, and Python 3 installed, run these commands from the repository root.

```bash
cd q3_deploy
cp -n .env.example .env
docker compose up --build -d --wait
curl -fsS http://127.0.0.1:8080/api/ready
bash scripts/smoke_test.sh
```

The smoke test uploads the bundled sample, runs OCR, approves one case at both stages, and verifies the account-opening receipt. The [operations runbook](q3_deploy/RUNBOOK.md) covers logs, OCR troubleshooting, and SQLite backup and restore.

## API

| Endpoint | Behavior |
| --- | --- |
| `POST /api/batches` | Import a CSV through the multipart `file` field. |
| `GET /api/batches/{id}` | Get batch counts and OCR progress. |
| `GET /api/batches/{id}/cases` | List cases with `status`, `page`, and `page_size` filters. |
| `POST /api/batches/{id}/process` | Queue pending cases for OCR. |
| `POST /api/cases/{id}/review` | Record an approval or rejection at stage 1 or 2. |
| `POST /api/batches/{id}/export` | Deliver approved cases or retry an outstanding export. |

## Tests and verification

Use Python 3.10 or newer and an activated virtual environment. Run from the repository root.

```bash
python -m pip install -r requirements.txt
python -m pytest q1_api/
```

- **CSV validation.** The bundled 50-row sample produced 43 accepted records and 7 row-level errors. [Sample data](data/account_applications.csv)
- **OCR recovery.** After a worker restart, the resumed batch matched the uninterrupted run, with 38 successful parses and 5 unreadable records. [Recovery results](REFLECTION.md#ocr-recovery)
- **Delivery retries.** The integration test forces a timeout after ingestion. Both exports were attempted twice, ingested once each by the mock receiver, and recorded with receipts in SQLite. [Integration test](q1_api/tests/test_export.py)

The demo uses a single API worker. The mock receiver keeps its deduplication records in memory, so restarting the receiver clears those records. [Design decisions and verification](REFLECTION.md)
