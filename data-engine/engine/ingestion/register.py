"""Cricsheet Register ingestion: external identifiers and name variations.

The Register (ODC-By 1.0) has four CSV files:
  people.csv       - Cricsheet person id, name, unique_name and external site keys
  names.csv        - name variations per person id
  venues.csv       - Cricsheet venue id, name, unique_name and external site keys
  venue_names.csv  - name variations per venue id

KRIKORA only enriches entities that already exist from match data and match on
a stable Cricsheet id. It never creates a player or venue from a name alone.
The Register has no batting/bowling styles or playing roles, so those fields
stay empty.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    DataSource,
    Player,
    PlayerAlias,
    SourceFile,
    SourceImportRun,
    Venue,
)
from engine.ingestion.pipeline import normalize_name

REGISTER_FILES = ("people.csv", "names.csv", "venues.csv", "venue_names.csv")
REGISTER_BASE_URL = "https://cricsheet.org/register/"
SOURCE_SLUG = "cricsheet_register"
ALIAS_SOURCE = "cricsheet_register"
_USER_AGENT = "KRIKORA-data-engine/1.0 (single register fetch)"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _download(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _read_csv(data: bytes) -> list[dict[str, str]]:
    text = data.decode("utf-8-sig", errors="replace")
    return list(csv.DictReader(io.StringIO(text)))


class RegisterIngestor:
    """Enrich existing players and venues from the Cricsheet Register."""

    def __init__(self, db: Session, dry_run: bool = False, register_dir: Path | None = None,
                 base_url: str = REGISTER_BASE_URL, timeout: int = 120) -> None:
        self.db = db
        self.dry_run = dry_run
        self.timeout = timeout
        self.base_url = base_url.rstrip("/") + "/"
        if register_dir is None:
            register_dir = get_settings().raw_dir / "register"
        self.register_dir = Path(register_dir)
        self.source = db.query(DataSource).filter(DataSource.slug == SOURCE_SLUG).one_or_none()
        if self.source is None:
            raise RuntimeError(f"source {SOURCE_SLUG!r} is not in the source registry; run seed-sources first")
        if self.source.status != "APPROVED":
            raise RuntimeError(f"source {SOURCE_SLUG!r} has status {self.source.status}; only APPROVED sources can be ingested")
        self._players: dict[str, Player] = {
            p.cricsheet_id: p for p in db.query(Player).filter(Player.cricsheet_id.isnot(None))
        }
        self._venues: dict[str, Venue] = {}
        for v in db.query(Venue):
            ids = v.identifier_sources or {}
            cid = ids.get("cricsheet_id") or ids.get("cricsheet")
            if cid:
                self._venues[str(cid)] = v
        self._aliases: dict[tuple[int, str], PlayerAlias] = {
            (a.player_id, a.normalized_alias): a
            for a in db.query(PlayerAlias).filter(PlayerAlias.source == ALIAS_SOURCE)
        }
        self.stats: dict[str, Any] = {
            "files": {}, "people_rows": 0, "players_matched": 0, "players_enriched": 0,
            "people_unmatched": 0, "aliases_added": 0, "aliases_existing": 0,
            "names_rows": 0, "names_matched": 0, "names_unmatched": 0,
            "venues_rows": 0, "venues_matched": 0, "venues_enriched": 0, "venues_unmatched": 0,
            "venue_names_rows": 0,
        }
        self.run_record: SourceImportRun | None = None

    # ------------------------------------------------------------------ fetch
    def _fetch_files(self, force: bool = False) -> dict[str, bytes]:
        self.register_dir.mkdir(parents=True, exist_ok=True)
        files: dict[str, bytes] = {}
        for name in REGISTER_FILES:
            dest = self.register_dir / name
            if dest.exists() and not force:
                files[name] = dest.read_bytes()
                continue
            data = _download(self.base_url + name, timeout=self.timeout)
            dest.write_bytes(data)
            files[name] = data
        return files

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _keys(row: dict[str, str]) -> dict[str, str]:
        return {
            k: v.strip() for k, v in row.items()
            if k and k.startswith("key_") and v and v.strip()
        }

    def _add_alias(self, player: Player, alias: str) -> bool:
        alias = (alias or "").strip()
        if not alias:
            return False
        norm = normalize_name(alias)
        if not norm:
            return False
        key = (player.id, norm)
        existing = self._aliases.get(key)
        if existing is not None:
            existing.verified = True
            return False
        obj = PlayerAlias(player_id=player.id, alias=alias, normalized_alias=norm,
                          source=ALIAS_SOURCE, verified=True)
        self.db.add(obj)
        self._aliases[key] = obj
        return True

    # ------------------------------------------------------------------- run
    def run(self, force_download: bool = False) -> dict[str, Any]:
        started = datetime.now(timezone.utc)
        files = self._fetch_files(force=force_download)
        for name, data in files.items():
            self.stats["files"][name] = {"size_bytes": len(data), "sha256": _sha256(data)}

        people = _read_csv(files["people.csv"])
        names = _read_csv(files["names.csv"])
        venues = _read_csv(files["venues.csv"])
        venue_names = _read_csv(files["venue_names.csv"])
        self.stats["people_rows"] = len(people)
        self.stats["names_rows"] = len(names)
        self.stats["venues_rows"] = len(venues)
        self.stats["venue_names_rows"] = len(venue_names)

        if not self.dry_run:
            self.run_record = SourceImportRun(
                source_id=self.source.id, run_type="REGISTER", status="RUNNING",
                dry_run=False, parameters={"register_files": list(REGISTER_FILES)},
            )
            self.db.add(self.run_record)
            self.db.flush()

        # People: identifiers, unique name, name alias
        for row in people:
            pid = (row.get("identifier") or "").strip()
            player = self._players.get(pid)
            if player is None:
                self.stats["people_unmatched"] += 1
                continue
            self.stats["players_matched"] += 1
            changed = False
            ids = dict(player.identifier_sources or {})
            if ids.get("cricsheet") != pid:
                ids["cricsheet"] = pid
                changed = True
            for k, v in self._keys(row).items():
                if ids.get(k) != v:
                    ids[k] = v
                    changed = True
            if ids.get("cricsheet_register") != "people.csv":
                ids["cricsheet_register"] = "people.csv"
                changed = True
            reg_unique = (row.get("unique_name") or "").strip()
            if reg_unique and not player.unique_name:
                player.unique_name = reg_unique
                changed = True
            reg_name = (row.get("name") or "").strip()
            if reg_name and reg_name != player.name:
                if self._add_alias(player, reg_name):
                    self.stats["aliases_added"] += 1
                else:
                    self.stats["aliases_existing"] += 1
            if changed:
                player.identifier_sources = ids
                if SOURCE_SLUG not in (player.data_sources or []):
                    player.data_sources = [*(player.data_sources or []), SOURCE_SLUG]
                self.stats["players_enriched"] += 1

        # Name variations
        for row in names:
            pid = (row.get("identifier") or "").strip()
            player = self._players.get(pid)
            if player is None:
                self.stats["names_unmatched"] += 1
                continue
            self.stats["names_matched"] += 1
            if self._add_alias(player, row.get("name") or ""):
                self.stats["aliases_added"] += 1
            else:
                self.stats["aliases_existing"] += 1

        # Venues: identifiers
        for row in venues:
            vid = (row.get("identifier") or "").strip()
            venue = self._venues.get(vid)
            if venue is None:
                self.stats["venues_unmatched"] += 1
                continue
            self.stats["venues_matched"] += 1
            ids = dict(venue.identifier_sources or {})
            changed = False
            for k, v in self._keys(row).items():
                if ids.get(k) != v:
                    ids[k] = v
                    changed = True
            if ids.get("cricsheet_register") != "venues.csv":
                ids["cricsheet_register"] = "venues.csv"
                changed = True
            if changed:
                venue.identifier_sources = ids
                self.stats["venues_enriched"] += 1

        finished = datetime.now(timezone.utc)
        if self.dry_run:
            self.db.rollback()
            out = dict(self.stats)
            out["dry_run"] = True
            out["duration_seconds"] = round((finished - started).total_seconds(), 2)
            return out

        # Provenance for the register files
        existing_sha = {
            sha for (sha,) in self.db.query(SourceFile.sha256).filter(SourceFile.source_id == self.source.id)
        }
        for name, meta in self.stats["files"].items():
            if meta["sha256"] in existing_sha:
                continue
            self.db.add(SourceFile(
                source_id=self.source.id, import_run_id=self.run_record.id, filename=name,
                sha256=meta["sha256"], size_bytes=meta["size_bytes"],
                source_url=self.base_url + name, archive_name="register",
                status="IMPORTED", matches_count=0,
            ))
        self.run_record.finished_at = finished
        self.run_record.status = "COMPLETED"
        self.run_record.files_processed = len(files)
        self.run_record.parameters = {**(self.run_record.parameters or {}), **{
            k: v for k, v in self.stats.items() if k != "files"
        }}
        self.source.last_successful_import_at = finished
        self.source.known_gaps = (
            "The Register has identifiers and name variations only. It has no batting/bowling "
            "styles, playing roles or dates of birth."
        )
        self.source.notes = "Ingested: external person/venue identifiers and name variations for entities matched by Cricsheet id."
        self.db.commit()

        out = dict(self.stats)
        out["dry_run"] = False
        out["run_id"] = self.run_record.id
        out["duration_seconds"] = round((finished - started).total_seconds(), 2)
        return out


def register_file_bytes(files: dict[str, bytes]) -> str:
    """Utility used by tests to describe fetched register files."""
    return json.dumps({k: _sha256(v) for k, v in sorted(files.items())})
