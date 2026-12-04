# Deployment and operations

See the [project quickstart](../README.md#run-the-demo) to start the stack and run the smoke test.

| File | Purpose |
|---|---|
| `Dockerfile` | API image, dependencies, application files, and startup command |
| `docker-compose.yml` | Services, persistent storage, health checks, and startup dependencies |
| `nginx.conf` | API and OCR routing, request-body limit, and proxy timeouts |
| `.env.example` | Environment variable names and non-secret example values |
| `scripts/backup.sh` | Database backup and retention of the seven most recent files |
| `scripts/smoke_test.sh` | One batch through import, OCR, both reviews, export, and delivery |
| `RUNBOOK.md` | Tested startup, log access, OCR diagnosis, and restore instructions |

The API image builds from the repository root. [Compose configuration](docker-compose.yml)

## Configure and start

Run these commands from `q3_deploy/`.

```bash
cp -n .env.example .env
docker compose up --build
```

The example environment file sets the database path and mock service addresses. See the [runbook](RUNBOOK.md) for configuration and startup checks.

After startup, run the smoke test in another terminal from `q3_deploy/`:

```bash
bash scripts/smoke_test.sh
```

## Nginx routing

Nginx forwards `/api/*` to the API and `/ocr/*` to the OCR mock, preserving the original path. The [runbook](RUNBOOK.md#proxy-limits-and-initial-data) describes the upload limit and timeouts.
