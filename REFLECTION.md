# Implementation reflection

Complete each section before submission. Replace bracketed prompts with decisions, measurements, or evidence. Use `Not completed` or `Not measured` where applicable, and explain the gap.

## 1. Design decisions

| Decision | Rationale |
|---|---|
| Database | SQLite lets the API and tests run locally without a separate database service. Each batch and its accepted cases are saved in one transaction. |
| Background OCR processing | [Describe how work is scheduled and how interrupted cases are processed again. Explain the approach.] |
| Review state machine | The transition table in q1_api/app/reviews.py maps each stage and decision to a required and target status. The SQL update checks the required status as it writes the decision. |
| Delivery idempotency key | [Identify the source of the key. Explain why retries reuse it and different exports receive different keys.] |

## 2. Mock observations and retry configuration

| Item | Measurement or decision |
|---|---|
| Observed OCR failure rates | [Record attempt counts and outcome rates. Describe the measurement method and test configuration.] |
| OCR timeout | [Record the timeout in seconds and explain the value using observations.] |
| Retry limit | [Record the attempt limit and backoff behavior.] |
| Exhausted retries | [Describe the stored status and reason, how staff find failed cases, and the next operational action.] |

## 3. Verification evidence

Provide command output, excerpts, or links to artifacts for each check.

### Q1 import and review verification

Uploading the 50-row sample CSV accepted 43 rows and rejected 7 (3 invalid dates of birth, 2 missing applicant names, and 2 duplicate case references). Batch detail reported 43 pending cases. With page_size=2, the first page returned APPL-2026-0001 and APPL-2026-0002 and reported a total of 43. Running `python -m pytest q1_api/` passed all 7 tests. The review tests simulate OCR completion in a temporary database.

### OCR recovery

[Include `/debug/requests` records and a final-state comparison between a clean run and a run interrupted by a worker termination, then processed again. State the result.]

### Account-opening submission

[Include `/debug/deliveries` records showing exactly one ingestion per export, including delivery retries after a lost response.]

### Backup retention

[Include before-and-after file listings showing that only the seven most recent backups remain.]

## 4. AI-generated code requiring further review

[Identify AI-generated code you do not fully understand. Include file paths, the behavior in question, and the review still needed. Enter `None` if applicable.]

## 5. Incomplete work and next steps

[List unfinished requirements, known failures, and their effect on the workflow. Describe what you would address with one additional day.]
