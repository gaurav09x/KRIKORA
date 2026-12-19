"""Enrich catalogue manifests (data/manifests/*.json) with match metadata from the database.

Run after an import if manifests were created before metadata enrichment existed:
    python scripts/enrich_manifests.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "backend", ROOT / "data-engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from app.core.config import get_settings  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.models import Match  # noqa: E402


def main() -> None:
    settings = get_settings()
    manifest_dir = settings.manifests_dir
    files = sorted(manifest_dir.glob("*.json"))
    if not files:
        print("no manifests found")
        return
    with SessionLocal() as db:
        meta = {
            m.source_match_id: m
            for m in db.query(Match.source_match_id, Match.match_type, Match.team_type, Match.gender, Match.match_date).all()
        }
    for path in files:
        data = json.loads(path.read_text(encoding="utf-8"))
        updated = 0
        for entry in data.get("entries", []):
            m = meta.get(str(entry.get("id")))
            if m:
                entry["match_type"] = m.match_type
                entry["team_type"] = m.team_type
                entry["gender"] = m.gender
                entry["date"] = m.match_date.isoformat()
                updated += 1
        path.write_text(json.dumps(data), encoding="utf-8")
        print(f"{path.name}: {updated}/{len(data.get('entries', []))} entries enriched")


if __name__ == "__main__":
    main()
