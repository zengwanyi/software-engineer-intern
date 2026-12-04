# Core API

The API entry point is `app.main:app`. Application modules live in `app/` and tests live in `tests/`. See the [API reference](../README.md#api) for endpoints.

## Start the API

From the repository root:

```bash
python -m pip install -r requirements.txt
cd q1_api
uvicorn app.main:app --reload
```

## Upload the sample batch

With the API running, open a second terminal at the repository root and upload the CSV as a multipart field named `file`.

```bash
curl -sS -F 'file=@data/account_applications.csv' http://localhost:8000/api/batches
```

The response contains the batch ID, accepted and rejected counts, and a row number and reason for each rejected row.

## Run tests

From the repository root:

```bash
python -m pytest q1_api/
```
