# Implementation reflection

## 1. Design decisions

| Decision | Rationale |
|---|---|
| Database | SQLite lets the API and tests run locally without a separate database service. Each batch and its accepted cases are saved in one transaction. |
| Background OCR processing | One executor thread processes pending cases off the request path. Each result and status update commits together. After restarting, staff trigger the batch again to pick up pending cases. |
| Review state machine | The transition table in q1_api/app/reviews.py maps each stage and decision to a required and target status. The SQL update checks the required status as it writes the decision. |
| Delivery idempotency key | Each export has a UUID stored with its exact CSV bytes in the same transaction as the case updates. Every delivery of those bytes uses that UUID; newly approved cases get a new export UUID. |

## 2. Mock observations and retry configuration

| Item | Measurement or decision |
|---|---|
| Observed OCR failure rates | One sequential attempt per accepted sample row (43 total, seed 42, two-second timeout): 25 ok (58.1%), 9 HTTP 500 (20.9%), 4 hangs (9.3%), 5 unreadable (11.6%). The debug log matched client outcomes. |
| OCR timeout | The two-second diagnostic deadline allowed the 25 successful responses through and bounded waits for the four recorded hangs. |
| Retry limit | Up to three attempts for HTTP 500 or transport errors, waiting 0.5 and 1 second before retries. HTTP 422 is terminal. |
| Exhausted retries | Filter the case list by status=ocr_failed and inspect ocr_error. Request a clearer scan for quality failures; inspect OCR connectivity and request logs for exhausted retries. |

## 3. Verification evidence

Provide command output, excerpts, or links to artifacts for each check.

### Q1 import and review verification

Uploading the 50-row sample CSV accepted 43 rows and rejected 7 (3 invalid dates of birth, 2 missing applicant names, and 2 duplicate case references). Batch detail reported 43 pending cases. With page_size=2, the first page returned APPL-2026-0001 and APPL-2026-0002 and reported a total of 43. Running `python -m pytest q1_api/` passed all 7 tests. The review tests simulate OCR completion in a temporary database.

### OCR recovery

With mock transient errors and delays disabled, the baseline and resumed batches had identical per-case statuses, parsed fields and failure reasons (38 successful and 5 unreadable). The interrupted worker had committed APPL-2026-0001. The debug log grew from 44 requests including baseline to 86 after restart: each of the 42 pending cases appeared once in the new entries, and APPL-2026-0001 appeared zero times.

### Account-opening submission

The integration test sent two separate one-row exports using the supplied mocks. With LOST_RATE=1, LOST_SECONDS=3 and a 0.5-second client timeout, the receiver ingested each file before the first response timed out. GET /debug/deliveries returned DLV-0001 (attempts=2) and DLV-0002 (attempts=2), with two distinct keys. SQLite held both receipts. Repeating export without new approvals returned 204. Reproduce with `python -m pytest -q q1_api/tests/test_export.py`.

### Backup retention

After seven online backups and one additional run, the directory contained the following files (UTC).

| Before | After |
|---|---|
| `applications-20261201T044452113982Z.sqlite3` | `applications-20261201T044452229724Z.sqlite3` |
| `applications-20261201T044452229724Z.sqlite3` | `applications-20261201T044452352400Z.sqlite3` |
| `applications-20261201T044452352400Z.sqlite3` | `applications-20261201T044452466935Z.sqlite3` |
| `applications-20261201T044452466935Z.sqlite3` | `applications-20261201T044452585515Z.sqlite3` |
| `applications-20261201T044452585515Z.sqlite3` | `applications-20261201T044452704074Z.sqlite3` |
| `applications-20261201T044452704074Z.sqlite3` | `applications-20261201T044452816518Z.sqlite3` |
| `applications-20261201T044452816518Z.sqlite3` | `applications-20261201T044501020789Z.sqlite3` |

A separate API container opened a restored copy of applications-20261201T044324680897Z.sqlite3. Batch fd65955f-e073-48c7-93b3-9b04acddd5d8 returned 43 accepted, 7 rejected, and counts of 1 exported, 34 ocr_done and 8 ocr_failed. The restored export receipt was DLV-0001.

## 4. AI-generated code requiring further review

Further review should focus on the transaction boundaries in q1_api/app/exports.py and worker lifetime in q1_api/app/batches.py. The lost-response and restart experiments exercised these paths. Concurrent exports from multiple API processes and shutdown during an active delivery deserve a separate walkthrough and fault-injection tests.

## 5. Incomplete work and next steps

The optional partner API and CI workflow were not implemented. The verified deployment uses one API worker. The mock receiver keeps its deduplication records in memory, so a receiver restart between ingestion and retry can lose that protection. With another day, add concurrent-export and restart-during-delivery tests and run the suite and Compose build on each push.
