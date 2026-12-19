"""Back up the local KRIKORA PostgreSQL database with pg_dump.

Usage (Git Bash / PowerShell):
    python scripts/backup_db.py                 # dump to backups/krikora_YYYYmmdd_HHMMSS.dump
    python scripts/backup_db.py --keep 7        # also delete dumps older than the 7 newest
    python scripts/backup_db.py --out backups/manual.dump

Restore:
    pg_restore --clean --if-exists --no-owner -d "postgresql://postgres:postgres@localhost:5432/krikora" backups/krikora_YYYYmmdd_HHMMSS.dump

The script reads DATABASE_URL from the environment or `.env`. It does not change the database.
"""
from __future__ import annotations

import argparse
import datetime as dt
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _database_url() -> str:
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("DATABASE_URL=") and not line.startswith("#"):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    import os
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    sys.path.insert(0, str(ROOT / "backend"))
    from app.core.config import get_settings
    return get_settings().database_url


def _pg_url(url: str) -> str:
    # SQLAlchemy driver suffix (e.g. postgresql+psycopg://) is not valid for pg_dump.
    if url.startswith("postgresql+"):
        url = "postgresql://" + url.split("://", 1)[1]
    return url


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a compressed PostgreSQL backup of KRIKORA.")
    parser.add_argument("--out", help="Output file path (default: backups/krikora_<UTC timestamp>.dump)")
    parser.add_argument("--keep", type=int, default=0, help="Keep only this many newest backups in the folder")
    args = parser.parse_args()

    url = _pg_url(_database_url())
    if not url.startswith("postgresql://"):
        print("Only PostgreSQL URLs are supported for pg_dump backups.")
        return 1
    pg_dump = shutil.which("pg_dump")
    if not pg_dump:
        print("pg_dump was not found on PATH. Add the PostgreSQL bin folder to PATH and try again.")
        return 1

    out_dir = ROOT / "backups"
    out_dir.mkdir(exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = pathlib.Path(args.out) if args.out else out_dir / f"krikora_{stamp}.dump"
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [pg_dump, "--no-owner", "--format=custom", "--file", str(out_path), url]
    print("Running: pg_dump --no-owner --format=custom --file <backup> <DATABASE_URL>")
    result = subprocess.run(cmd)
    if result.returncode != 0:
        print("Backup failed. pg_dump exit code:", result.returncode)
        return result.returncode
    size = out_path.stat().st_size
    print(f"Backup written: {out_path} ({size:,} bytes)")

    if args.keep > 0:
        dumps = sorted(out_path.parent.glob("krikora_*.dump"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in dumps[args.keep:]:
            old.unlink()
            print("Deleted old backup:", old.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
