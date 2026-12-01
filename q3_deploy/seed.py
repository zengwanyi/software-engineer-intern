"""Import the bundled sample on first Compose startup."""
import os
import sqlite3
from contextlib import closing

from fastapi import UploadFile

from app.batches import import_batch


def main():
    with closing(sqlite3.connect(os.environ["DATABASE_PATH"])) as db:
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='batches'"
        ).fetchone()
        if exists and db.execute("SELECT 1 FROM batches LIMIT 1").fetchone():
            return
    with open("/srv/data/account_applications.csv", "rb") as sample:
        result = import_batch(UploadFile(file=sample, filename="account_applications.csv"))
    print("Seeded sample batch", result["batch_id"], flush=True)


if __name__ == "__main__":
    main()
