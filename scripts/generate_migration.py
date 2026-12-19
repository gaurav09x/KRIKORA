"""Generate database/migrations/0001_initial.sql (PostgreSQL DDL) from the SQLAlchemy models."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "data-engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from sqlalchemy.dialects import postgresql  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

from app.models import Base  # noqa: E402


def main() -> None:
    dialect = postgresql.dialect()
    lines = [
        "-- KRIKORA initial schema (PostgreSQL). Generated from backend/app/models/__init__.py.",
        "-- Apply with: psql -U postgres -d krikora -f database/migrations/0001_initial.sql",
        "-- Idempotent for fresh databases only (no DROP statements are issued).",
        "",
    ]
    for table in Base.metadata.sorted_tables:
        lines.append(str(CreateTable(table).compile(dialect=dialect)).strip() + ";")
        for index in table.indexes:
            lines.append(str(CreateIndex(index).compile(dialect=dialect)).strip() + ";")
        lines.append("")
    out = ROOT / "database" / "migrations" / "0001_initial.sql"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out} ({len(Base.metadata.sorted_tables)} tables)")


if __name__ == "__main__":
    main()
