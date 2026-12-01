# AI interaction record

The entries summarize the Codex development chat. Prompt summaries are paraphrases. Codex supplied substantial code, including examples the candidate placed into the repository, and later edited files and ran verification directly.

| Prompt or interaction | Adopted output and affected files | Changes following review or testing |
|---|---|---|
| Review the assignment and guide initial development. | Selected SQLite, multipart CSV uploads and a single FastAPI application; tested both mock contracts before integration. See q1_api/README.md and REFLECTION.md. | Measured real OCR outcomes separately from the configured probabilities. |
| Implement the first import endpoint and guide the next tests after each terminal result. | Generated import validation, batch statistics, pagination and guarded two-stage review transitions in q1_api/app/batches.py and reviews.py, with API tests. | After the scaffold import test failed, unified tests on app.main and configured q1_api/pytest.ini. |
| Guide background processing, retries and diagnosis of repeated timeouts. | Generated the single-worker implementation and bounded retries in q1_api/app/batches.py and ocr.py, plus test_ocr_process.py. | Compared client failures with the mock request log, explicitly configured the mock origin and local proxy exclusions, and verified the route with an unreadable scan. |
| Verify worker crash recovery. | Guided a separate seeded baseline, worker interruption, restart and per-case comparison. Evidence is in REFLECTION.md. | Disabled random transient faults for the controlled comparison after measuring them separately. |
| Implement export and account-opening delivery directly. | Added q1_api/app/exports.py and test_export.py. One transaction freezes CSV bytes and updates the cases; the export UUID identifies every delivery attempt. | Tested a lost response after ingestion with the real mock and compared its debug receipts with SQLite. |
| Guide container deployment, backups and restoration; perform final acceptance. | Generated readiness, Compose health checks, smoke and backup scripts, first-start seeding and operations documentation in q1_api/app/main.py and q3_deploy/. | Corrected template service URL variable names, checked oversized uploads and verified restored counts and a receipt in an independent API container. |
