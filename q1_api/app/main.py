"""Securities account identity verification: API entry point.

Keep the ASGI entry point importable as `app.main:app` from q1_api/.
Organize application modules within this package. The repository README
defines fixed paths and names in section 2.
"""

import os
import sqlite3
from contextlib import closing

from fastapi import FastAPI, HTTPException
from .batches import router as batches_router
from .reviews import router as reviews_router
from .exports import router as exports_router

app = FastAPI(title="Securities Account Identity Verification")
app.include_router(batches_router)
app.include_router(reviews_router)
app.include_router(exports_router)

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/ready")
def ready():
    db_path = os.environ.get("DATABASE_PATH", "applications.sqlite3")
    try:
        with closing(sqlite3.connect(db_path, timeout=1)) as db:
            db.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone()
    except sqlite3.Error as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ready"}