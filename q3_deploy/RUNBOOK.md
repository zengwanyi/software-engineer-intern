# Operations runbook

Run commands from `q3_deploy/`.

## Start and verify

On first setup run `cp -n .env.example .env`. Use the mounted database path under /data and the Compose service origins for OCR and onboarding. Run `docker compose up --build -d --wait`, then `docker compose ps` and `curl -fsS http://127.0.0.1:8080/api/ready`. Readiness checks SQLite. Run `bash scripts/smoke_test.sh` to create a sample batch, exercise both reviews and verify its onboarding receipt.

## Inspect logs and OCR

Run `docker compose logs --tail=100 api mock_ocr mock_onboarding nginx` (add -f to follow). SQLite runs inside the API container. Check API logs for database errors. For a failed batch, set BATCH to its ID and run:

```bash
curl -fsS "http://127.0.0.1:8080/api/batches/$BATCH/cases?status=ocr_failed"
docker compose exec -T mock_ocr python -c 'from urllib.request import urlopen; print(urlopen("http://127.0.0.1:9100/debug/requests").read().decode())'
```

Match case_ref to case_id in the OCR log and inspect ocr_error. Request a corrected scan for a quality failure. For exhausted retries check mock health, API configuration and proxy exclusions. After restoring connectivity or restarting the API, POST to /api/batches/$BATCH/process to resume pending cases. Already failed cases require a new import to process again.

## Back up and restore

Run `bash scripts/backup.sh` while the stack is up. Completed snapshots are in backups/ with UTC timestamps; the latest seven are retained. To validate a restore independently, choose a backup and known batch ID and run:

```bash
read -r -p 'Backup file: ' backup
read -r -p 'Known batch ID: ' batch
restore_dir=$(mktemp -d)
cp "$backup" "$restore_dir/applications.sqlite3"
container=$(docker run --rm -d -p 127.0.0.1::8000 \
  -v "$restore_dir:/data" -e DATABASE_PATH=/data/applications.sqlite3 \
  "$(docker compose images -q api)")
url="http://$(docker port "$container" 8000/tcp)"
curl --retry 10 --retry-connrefused --retry-delay 1 -fsS "$url/api/batches/$batch"
docker stop "$container"
```

Compare batch counts with the backup record. The verified drill restored the batch and export receipt documented in REFLECTION.md. The temporary container uses its own restored database.

## Proxy limits and initial data

On an empty volume the API imports the bundled sample once. nginx accepts request bodies up to 5 MiB to allow larger CSV batches. The 3-second connect timeout bounds upstream connection setup; the 15-second read timeout allows the default three delivery attempts and backoff while bounding direct OCR stalls. Set NGINX_PORT to change the default loopback port 8080.
