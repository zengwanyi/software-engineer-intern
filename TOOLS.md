# Tool usage record

| Tool or source | Use | Files materially influenced |
|---|---|---|
| OpenAI Codex | Proposed the design, generated substantial application and test code, interpreted terminal output, implemented export delivery, and helped write and verify deployment and submission documentation. | q1_api/app/, q1_api/tests/, q3_deploy/, REFLECTION.md, AI_LOG.md |
| Exercise README and module READMEs | Supplied the API, state machine, repository layout and acceptance criteria. | q1_api/, q2_integration/, q3_deploy/ |
| Supplied mock service contracts and Python implementations | Defined OCR outcomes, request logs, ingestion receipts and key-based deduplication. Both mocks were used in integration checks. | q1_api/app/ocr.py, q1_api/app/batches.py, q1_api/app/exports.py, q1_api/tests/test_export.py |
| pytest, FastAPI TestClient, HTTPX, curl and Python sqlite3 | Exercised API requests, inspected persisted results and compared interrupted and clean runs. | q1_api/tests/, REFLECTION.md |
| Docker Compose and nginx | Verified startup ordering, storage, proxy routing and end-to-end delivery in an isolated deployment. | q3_deploy/ |

See [AI interaction record](AI_LOG.md) for adopted suggestions and subsequent changes.
