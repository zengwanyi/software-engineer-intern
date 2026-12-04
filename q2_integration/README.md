# OCR integration and export delivery

The FastAPI service uses the [mock OCR service](../mock_ocr/README.md) for identity extraction and the [mock account-opening service](../mock_onboarding/README.md) for CSV delivery. See the [project workflow](../README.md#workflow) for the full sequence.

## Run without Docker

Start each service in a separate terminal from the repository root:

```bash
python3 mock_ocr/server.py
```

```bash
python3 mock_onboarding/server.py
```

```bash
cd q1_api
uvicorn app.main:app --reload
```

See [configuration and export](#configuration-and-export) for service origins and [verification results](../REFLECTION.md#3-verification-evidence) for retry and recovery behavior.

## Configuration and export

Set OCR_BASE_URL and ONBOARDING_BASE_URL to the service origins (defaults: http://127.0.0.1:9100 and http://127.0.0.1:9200). OCR_TIMEOUT_SECONDS and ONBOARDING_TIMEOUT_SECONDS default to 2 seconds. For local OCR, include 127.0.0.1 and localhost in NO_PROXY when using an environment proxy.

POST /api/batches/{id}/export sends the approved applicants' original CSV columns in import order. The response includes the export ID, case count and onboarding receipt. With no new approvals or outstanding delivery, it returns 204. After a delivery failure or API restart, repeat the same POST to resume the stored export using the original key and bytes. If additional approvals accumulated during the outage, POST again after receipt to export those cases.
