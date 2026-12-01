#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
backup_dir=${BACKUP_DIR:-./backups}
mkdir -p "$backup_dir"
umask 077

# 先写临时文件，避免中断后留下看似完整的备份。
partial=$(mktemp "$backup_dir/.partial.XXXXXXXX")
trap 'rm -f "$partial"' EXIT

docker compose exec -T api python - <<'PY' > "$partial"
import os
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

source = Path(os.environ["DATABASE_PATH"]).resolve()
with tempfile.TemporaryDirectory() as tmp:
    snapshot = Path(tmp) / "snapshot.sqlite3"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(snapshot)) as dst:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("SQLite backup failed its integrity check")

    with snapshot.open("rb") as stream:
        shutil.copyfileobj(stream, sys.stdout.buffer)
PY

python3 - "$partial" "$backup_dir" <<'PY'
import sys
from datetime import datetime, timezone
from pathlib import Path

partial = Path(sys.argv[1])
directory = Path(sys.argv[2])
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
target = directory / f"applications-{stamp}.sqlite3"
partial.replace(target)

backups = sorted(directory.glob("applications-*.sqlite3"), reverse=True)
for old in backups[7:]:
    old.unlink(missing_ok=True)

print(f"Backup saved: {target}")
PY