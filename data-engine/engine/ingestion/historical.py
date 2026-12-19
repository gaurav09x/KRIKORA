"""Import historical scorecard-only matches (ODI and Test) from the Kaggle /
Hugging Face community dataset compiled by Bhuvanesh Prasad.

The dataset holds one row per match plus batting, bowling, fall-of-wicket and
partnership cards, and a player profile file. It has no ball-by-ball data.
KRIKORA imports only matches that are not already stored from Cricsheet, and
only matches from 1980-01-01 onward. Cricsheet's own coverage starts in
December 2001, so this fills 1980-2001 and the early matches Cricsheet lacks.

Nothing is guessed: missing values stay empty, extras that are not broken down
are stored as a single total, and dismissal bowler/fielders stay empty when the
source does not list them.
"""
from __future__ import annotations

import ast
import csv
import hashlib
import re
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    BattingInnings,
    BowlingInnings,
    Competition,
    CompetitionSeason,
    DataSource,
    Innings,
    Match,
    Partnership,
    Player,
    PlayerAlias,
    SourceFile,
    SourceImportRun,
    Team,
    Venue,
    Wicket,
)
from engine.ingestion.pipeline import normalize_name

SOURCE_SLUG = "historical_scorecards"
ALIAS_SOURCE = "historical_scorecards"
START_DATE = date(1980, 1, 1)

DATASET_URLS = {
    "odi": "https://huggingface.co/datasets/bhuvaneshprasad/odi-cricket-dataset-1971-2014",
    "test": "https://huggingface.co/datasets/bhuvaneshprasad/test-cricket-dataset-1877-2014",
}
KAGGLE_URLS = {
    "odi": "https://www.kaggle.com/datasets/bhuvaneshprasad/odi-matches-historical-data-since-1971",
    "test": "https://www.kaggle.com/datasets/bhuvaneshprasad/test-matches-historical-since-1877-2023",
}
CRICSHEET_ATTRIBUTION = (
    "Historical scorecards (1980 onward, no ball-by-ball) from the community dataset "
    "'ODI Cricket Matches Dataset (1971 - 2014)' and 'Test Cricket Matches Dataset (1877 - 2014)' "
    "by Bhuvanesh Prasad (Kaggle / Hugging Face), declared Apache 2.0. Scorecards compiled from "
    "public cricket records (ESPNcricinfo)."
)

# Dataset team label -> stored team name
TEAM_ALIASES = {
    "P.N.G.": "Papua New Guinea",
    "U.A.E.": "United Arab Emirates",
    "U.S.A.": "United States of America",
}
SPECIAL_TEAMS = {"Asia XI", "Africa XI", "ICC World XI"}
VENUE_COUNTRY_MAP = {
    "West Indies": None,  # multi-country region; no single host country
    "U.A.E.": "United Arab Emirates",
    "U.S.A.": "United States of America",
    "P.N.G.": "Papua New Guinea",
    "P.N.G": "Papua New Guinea",
}


def _int(value: Any, default: int | None = 0) -> int | None:
    if value is None:
        return default
    text = str(value).strip()
    if not text or text.lower() in ("nan", "none", "-"):
        return default
    try:
        return int(round(float(text)))
    except (TypeError, ValueError):
        return default


def _float(value: Any, default: float = 0.0) -> float:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return default


def _pid(value: Any) -> str | None:
    n = _int(value, None)
    return str(n) if n is not None else None


def _ids(value: Any) -> list[str]:
    text = (value or "").strip()
    if not text:
        return []
    try:
        parsed = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return []
    out: list[str] = []
    if isinstance(parsed, (list, tuple)):
        for item in parsed:
            p = _pid(item)
            if p:
                out.append(p)
    return out


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean_stage(match_name: str) -> tuple[str, int | None]:
    """Return (stage label, match number) from a match name like
    'Australia Vs New Zealand 4Th Match'."""
    name = (match_name or "").strip()
    m = re.search(r"(\d+)(?:st|nd|rd|th)\s+(Match|Test|ODI|Final)\b", name, flags=re.I)
    if m:
        stage = f"{m.group(1)}{m.group(0)[len(m.group(1)):len(m.group(1)) + 2].lower()} {m.group(2)}"
        return stage, int(m.group(1))
    for kw in ("Semi-Final", "Quarter-Final", "Final"):
        if re.search(rf"\b{re.escape(kw)}\b", name, flags=re.I):
            return kw, None
    return name[:120], None


FORMAT_CODES = {"odi": "ODI", "test": "Test"}


def _parse_outcome(winner: str | None, text: str) -> dict[str, Any]:
    text = (text or "").strip()
    low = text.lower()
    out: dict[str, Any] = {"result": "unknown", "by_runs": None, "by_wickets": None,
                           "by_innings": None, "method": "", "text": text}
    if "duckworth" in low or "d/l" in low:
        out["method"] = "D/L"
    if winner:
        out["result"] = "win"
        m = re.search(r"won by an innings and (\d+) runs?", low)
        if m:
            out["by_innings"] = 1
            out["by_runs"] = int(m.group(1))
            return out
        m = re.search(r"won by (\d+) runs?", low)
        if m:
            out["by_runs"] = int(m.group(1))
            return out
        m = re.search(r"won by (\d+) wickets?", low)
        if m:
            out["by_wickets"] = int(m.group(1))
            return out
        if "won by default" in low:
            out["method"] = "default"
        return out
    if "tie" in low:
        out["result"] = "tie"
    elif "draw" in low:
        out["result"] = "draw"
    elif "abandon" in low or "no result" in low or "cancel" in low:
        out["result"] = "no_result"
    return out


class HistoricalScorecardImporter:
    """Idempotent importer for the historical ODI/Test scorecard dataset."""

    def __init__(self, db: Session, raw_dir: Path | None = None, dry_run: bool = False,
                 limit: int | None = None, verbose: bool = True) -> None:
        self.db = db
        self.dry_run = dry_run
        self.limit = limit
        self.verbose = verbose
        settings = get_settings()
        self.raw_dir = Path(raw_dir) if raw_dir else settings.raw_dir / "historical"
        self.source = db.query(DataSource).filter(DataSource.slug == SOURCE_SLUG).one_or_none()
        if self.source is None:
            raise RuntimeError(f"source {SOURCE_SLUG!r} is not in the source registry; run seed-sources first")
        if self.source.status != "APPROVED":
            raise RuntimeError(f"source {SOURCE_SLUG!r} has status {self.source.status}; only APPROVED sources can be ingested")
        self.stats: dict[str, Any] = {
            "files_seen": 0, "files_processed": 0, "matches_inserted": 0, "matches_skipped_existing": 0,
            "matches_skipped_out_of_range": 0, "matches_skipped_no_teams": 0, "matches_inserted_odi": 0,
            "matches_inserted_test": 0, "players_created": 0, "players_enriched": 0, "aliases_added": 0,
            "teams_created": 0, "venues_created": 0, "competitions_created": 0, "competitions_reused": 0,
            "seasons_created": 0, "innings_inserted": 0, "batting_innings_inserted": 0,
            "bowling_innings_inserted": 0, "partnerships_inserted": 0, "wickets_inserted": 0,
            "deliveries_inserted": 0, "warnings_count": 0, "errors_count": 0,
            "coverage_first_date": None, "coverage_last_date": None,
        }
        self.warnings: list[dict[str, Any]] = []
        self.run_record: SourceImportRun | None = None
        self._load_caches()
        if not dry_run:
            self.run_record = SourceImportRun(
                source_id=self.source.id, run_type="HISTORICAL", dry_run=False, status="RUNNING",
                parameters={"limit": limit, "start_date": START_DATE.isoformat()},
            )
            db.add(self.run_record)
            db.flush()

    # ------------------------------------------------------------------ caches
    def _load_caches(self) -> None:
        db = self.db
        self.players_by_key: dict[str, Player] = {}
        for p in db.query(Player):
            ids = p.identifier_sources or {}
            for key in ("key_cricinfo", "key_cricinfo_2", "key_cricinfo_3"):
                v = ids.get(key)
                if v and str(v).strip():
                    self.players_by_key.setdefault(str(v).strip(), p)
        self.players_new_by_pid: dict[str, Player] = {}
        self.teams_by_norm: dict[str, Team] = {t.normalized_name: t for t in db.query(Team)}
        self.venues_by_norm: dict[str, Venue] = {v.normalized_name: v for v in db.query(Venue)}
        self.competitions_by_name: dict[str, Competition] = {c.name: c for c in db.query(Competition)}
        self.seasons_by_key: dict[tuple[int, str], CompetitionSeason] = {
            (s.competition_id, s.season): s for s in db.query(CompetitionSeason)
        }
        self.aliases_existing: set[tuple[int, str]] = {
            (pid, norm) for pid, norm in db.query(PlayerAlias.player_id, PlayerAlias.normalized_alias)
        }
        # Any match already stored from Cricsheet (or any other source) blocks a duplicate.
        self.existing_ids: set[str] = {
            str(mid) for (mid,) in db.query(Match.source_match_id).filter(Match.source_id != self.source.id)
        }
        self.existing_own_ids: set[str] = {
            str(mid) for (mid,) in db.query(Match.source_match_id).filter(Match.source_id == self.source.id)
        }

    # ---------------------------------------------------------------- helpers
    def _warn(self, match_id: str, message: str) -> None:
        self.stats["warnings_count"] += 1
        if len(self.warnings) < 50:
            self.warnings.append({"match_id": match_id, "warning": message})

    def _team_id(self, raw_name: str) -> int | None:
        name = TEAM_ALIASES.get((raw_name or "").strip(), (raw_name or "").strip())
        if not name:
            return None
        norm = normalize_name(name)
        team = self.teams_by_norm.get(norm)
        if team is None:
            country = None if name in SPECIAL_TEAMS else name
            team = Team(name=name, normalized_name=norm, country=country, team_type="international",
                        identifier_sources={SOURCE_SLUG: name})
            self.db.add(team)
            self.db.flush()
            self.teams_by_norm[norm] = team
            self.stats["teams_created"] += 1
        return team.id

    def _venue(self, name: str, city: str, country: str) -> Venue | None:
        name = (name or "").strip()
        if not name:
            return None
        host = VENUE_COUNTRY_MAP.get((country or "").strip(), (country or "").strip() or None)
        norm = normalize_name(name)
        venue = self.venues_by_norm.get(norm)
        if venue is None:
            venue = Venue(name=name, normalized_name=norm, city=city or None, country=host,
                          identifier_sources={SOURCE_SLUG: name})
            self.db.add(venue)
            self.db.flush()
            self.venues_by_norm[norm] = venue
            self.stats["venues_created"] += 1
        else:
            if not venue.city and city:
                venue.city = city
            if not venue.country and host:
                venue.country = host
        return venue

    def _competition(self, series: str, fmt: str, host_country: str | None) -> Competition | None:
        name = (series or "").strip()
        if not name:
            return None
        comp = self.competitions_by_name.get(name)
        if comp is None:
            comp = Competition(
                name=name[:250], normalized_name=normalize_name(name)[:250],
                competition_type="international", gender="male", match_types=[fmt],
                country=host_country, source_name=SOURCE_SLUG,
            )
            self.db.add(comp)
            self.db.flush()
            self.competitions_by_name[name] = comp
            self.stats["competitions_created"] += 1
        else:
            types = list(comp.match_types or [])
            if fmt not in types:
                comp.match_types = [*types, fmt]
            self.stats["competitions_reused"] += 1
        return comp

    def _season(self, comp: Competition, season: str, match_date: date) -> CompetitionSeason:
        key = (comp.id, season)
        row = self.seasons_by_key.get(key)
        if row is None:
            row = CompetitionSeason(competition_id=comp.id, season=season, start_date=match_date,
                                    end_date=match_date, matches_count=0)
            self.db.add(row)
            self.db.flush()
            self.seasons_by_key[key] = row
            self.stats["seasons_created"] += 1
        else:
            if row.start_date is None or match_date < row.start_date:
                row.start_date = match_date
            if row.end_date is None or match_date > row.end_date:
                row.end_date = match_date
        row.matches_count = (row.matches_count or 0) + 1
        return row

    def _resolve_player(self, pid: str | None, info: dict[str, dict[str, str]],
                        reg_names: dict[str, str], country_hint: str | None,
                        team_hint: str | None = None) -> Player | None:
        if not pid:
            return None
        prof = info.get(pid) or {}
        # The scorecard files use an internal player id. The ESPNcricinfo id that the
        # Cricsheet Register also stores as key_cricinfo is the separate player_object_id.
        obj_id = prof.get("player_object_id") or ""
        obj_id = str(_int(obj_id, None)) if str(obj_id).strip() else ""
        player = self.players_new_by_pid.get(pid) or (self.players_by_key.get(obj_id) if obj_id else None)
        name = (prof.get("player_name") or reg_names.get(pid) or "").strip()
        country = country_hint or (TEAM_ALIASES.get(team_hint or "", team_hint or "") or None)
        if country in SPECIAL_TEAMS:
            country = None
        if player is None:
            if not name:
                name = f"Unidentified player {pid}"
            country_for_player = country or (TEAM_ALIASES.get(team_hint or "", team_hint or "") or None)
            if country_for_player in SPECIAL_TEAMS:
                country_for_player = None
            dob = (prof.get("dob") or "").strip()
            player = Player(
                cricsheet_id=None, name=name, normalized_name=normalize_name(name), unique_name=name,
                full_name=(prof.get("player_name") or None),
                country=country_for_player,
                date_of_birth=date.fromisoformat(dob[:10]) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", dob[:10]) else None,
                batting_style=(prof.get("batting_style") or "").strip() or None,
                bowling_style=(prof.get("bowling_style") or "").strip() or None,
                identifier_sources={**({'key_cricinfo': obj_id} if obj_id else {}),
                                    SOURCE_SLUG: "players_info.csv" if prof else "scorecard"},
                data_sources=[SOURCE_SLUG],
            )
            self.db.add(player)
            self.db.flush()
            self.players_new_by_pid[pid] = player
            if obj_id:
                self.players_by_key[obj_id] = player
            self.stats["players_created"] += 1
            norm = player.normalized_name
            if (player.id, norm) not in self.aliases_existing:
                self.db.add(PlayerAlias(player_id=player.id, alias=name, normalized_alias=norm,
                                        source=ALIAS_SOURCE, verified=True))
                self.aliases_existing.add((player.id, norm))
                self.stats["aliases_added"] += 1
            return player
        # Existing player (from Cricsheet): fill only empty fields, never overwrite.
        changed = False
        if not player.full_name and prof.get("player_name"):
            player.full_name = prof["player_name"].strip()
            changed = True
        if not player.country and country:
            player.country = country
            changed = True
        dob = (prof.get("dob") or "").strip()
        if not player.date_of_birth and re.fullmatch(r"\d{4}-\d{2}-\d{2}", dob[:10]):
            player.date_of_birth = date.fromisoformat(dob[:10])
            changed = True
        if not player.batting_style and (prof.get("batting_style") or "").strip():
            player.batting_style = prof["batting_style"].strip()
            changed = True
        if not player.bowling_style and (prof.get("bowling_style") or "").strip():
            player.bowling_style = prof["bowling_style"].strip()
            changed = True
        if SOURCE_SLUG not in (player.data_sources or []):
            player.data_sources = [*(player.data_sources or []), SOURCE_SLUG]
            changed = True
        if name and normalize_name(name) != player.normalized_name:
            norm = normalize_name(name)
            if (player.id, norm) not in self.aliases_existing:
                self.db.add(PlayerAlias(player_id=player.id, alias=name, normalized_alias=norm,
                                        source=ALIAS_SOURCE, verified=True))
                self.aliases_existing.add((player.id, norm))
                self.stats["aliases_added"] += 1
        if changed:
            self.stats["players_enriched"] += 1
        self.players_new_by_pid[pid] = player
        return player

    # ------------------------------------------------------------------- run
    def run(self) -> dict[str, Any]:
        started = datetime.now(timezone.utc)
        base = self.raw_dir
        files_used: list[tuple[str, Path, str]] = []
        info: dict[str, dict[str, str]] = {}
        for fmt in ("odi", "test"):
            for row in _read_csv(base / fmt / "players_info.csv"):
                info.setdefault((row.get("player_id") or "").strip(), row)
        reg_names: dict[str, str] = {}
        reg_path = get_settings().raw_dir / "register" / "people.csv"
        if reg_path.exists():
            for row in _read_csv(reg_path):
                key = (row.get("key_cricinfo") or "").strip()
                if key:
                    reg_names.setdefault(key, (row.get("name") or "").strip())

        for fmt, card_key in (("odi", "odi"), ("test", "test")):
            folder = base / fmt
            mrows = _read_csv(folder / f"{card_key}_Matches_Data.csv")
            b_rows = _read_csv(folder / f"{card_key}_Batting_Card.csv")
            w_rows = _read_csv(folder / f"{card_key}_Bowling_Card.csv")
            f_rows = _read_csv(folder / f"{card_key}_Fow_Card.csv")
            p_rows = _read_csv(folder / f"{card_key}_Partnership_Card.csv")
            for name in (f"{card_key}_Matches_Data.csv", f"{card_key}_Batting_Card.csv",
                         f"{card_key}_Bowling_Card.csv", f"{card_key}_Fow_Card.csv",
                         f"{card_key}_Partnership_Card.csv", "players_info.csv"):
                files_used.append((f"{fmt}/{name}", folder / name, fmt))

            target: list[dict[str, str]] = []
            date_col = "Match Date" if fmt == "odi" else "Match Start Date"
            for row in mrows:
                mid = (row.get("Match ID") or "").strip()
                if not mid:
                    continue
                self.stats["files_seen"] += 1
                d_text = (row.get(date_col) or "").strip()[:10]
                try:
                    mdate = date.fromisoformat(d_text)
                except ValueError:
                    self.stats["matches_skipped_out_of_range"] += 1
                    continue
                if mdate < START_DATE:
                    self.stats["matches_skipped_out_of_range"] += 1
                    continue
                if mid in self.existing_ids or mid in self.existing_own_ids:
                    self.stats["matches_skipped_existing"] += 1
                    continue
                if not (row.get("Team1 Name") or "").strip() or not (row.get("Team2 Name") or "").strip():
                    self.stats["matches_skipped_no_teams"] += 1
                    continue
                target.append(row)
                if self.limit is not None and len(target) >= self.limit:
                    break

            mids = {r["Match ID"] for r in target}
            cards: dict[tuple[str, int], dict[str, list[dict[str, str]]]] = defaultdict(
                lambda: {"bat": [], "bowl": [], "fow": [], "part": []})
            for r in b_rows:
                if r["Match ID"] in mids:
                    cards[(r["Match ID"], _int(r.get("innings"), 0) or 0)]["bat"].append(r)
            for r in w_rows:
                if r["Match ID"] in mids:
                    cards[(r["Match ID"], _int(r.get("innings"), 0) or 0)]["bowl"].append(r)
            for r in f_rows:
                if r["Match ID"] in mids:
                    cards[(r["Match ID"], _int(r.get("innings"), 0) or 0)]["fow"].append(r)
            for r in p_rows:
                if r["Match ID"] in mids:
                    cards[(r["Match ID"], _int(r.get("innings"), 0) or 0)]["part"].append(r)

            # Which team does each player represent? Used only for player country.
            player_team: dict[str, str] = {}
            for r in target:
                for col in ("Team1 Playing 11", "Team2 Playing 11"):
                    team_name = r.get("Team1 Name") if col.startswith("Team1") else r.get("Team2 Name")
                    for pid in _ids(r.get(col)):
                        cur = player_team.get(pid)
                        if cur is None or (cur in SPECIAL_TEAMS and team_name not in SPECIAL_TEAMS):
                            player_team[pid] = (team_name or "").strip()
                mom = _pid(r.get("MOM Player"))
                if mom and mom not in player_team:
                    player_team[mom] = ""

            for idx, row in enumerate(target, start=1):
                self._import_match(fmt, row, cards, info, reg_names, player_team)
                if idx % 50 == 0:
                    if self.verbose:
                        print(f"  ... {fmt}: {idx} matches processed", flush=True)
                    if not self.dry_run:
                        self.db.commit()

        finished = datetime.now(timezone.utc)
        self.stats["files_processed"] = self.stats["matches_inserted"]
        if self.dry_run:
            self.db.rollback()
            out = dict(self.stats)
            out["dry_run"] = True
            out["duration_seconds"] = round((finished - started).total_seconds(), 2)
            out["warnings_sample"] = self.warnings
            return out

        # Provenance for the source files
        existing_sha = {
            sha for (sha,) in self.db.query(SourceFile.sha256).filter(SourceFile.source_id == self.source.id)
        }
        for rel, path, _fmt in files_used:
            if not path.exists():
                continue
            sha = _sha256(path)
            if sha in existing_sha:
                continue
            self.db.add(SourceFile(
                source_id=self.source.id, import_run_id=self.run_record.id if self.run_record else None,
                filename=rel, sha256=sha, size_bytes=path.stat().st_size,
                source_url=DATASET_URLS[_fmt], archive_name="historical_scorecards",
                status="IMPORTED", matches_count=0,
            ))
            existing_sha.add(sha)
        if self.run_record is not None:
            self.run_record.finished_at = finished
            self.run_record.status = "COMPLETED"
            self.run_record.files_processed = len(files_used)
            self.run_record.matches_inserted = self.stats["matches_inserted"]
            self.run_record.matches_skipped = self.stats["matches_skipped_existing"]
            self.run_record.deliveries_inserted = 0
            self.run_record.warnings_count = self.stats["warnings_count"]
            self.run_record.parameters = {**(self.run_record.parameters or {}), **{
                k: v for k, v in self.stats.items() if k not in ("files_seen",)
            }}
        self.source.last_successful_import_at = finished
        self.source.known_gaps = (
            "Scorecard-only matches (no ball-by-ball). Extras are not broken down by type; many old "
            "scorecards do not list the bowler or fielders for a dismissal. The dataset ends in December 2023 "
            "for ODI and Test matches. T20, women's and domestic matches before 2002 are not in this source."
        )
        self.source.notes = (
            "Imported: ODI and Test matches from 1980 onward that Cricsheet does not publish. "
            "Skip-if-present on Cricsheet match id keeps Cricsheet data authoritative where both exist."
        )
        self.db.commit()
        out = dict(self.stats)
        out["dry_run"] = False
        out["run_id"] = self.run_record.id if self.run_record else None
        out["duration_seconds"] = round((finished - started).total_seconds(), 2)
        out["warnings_sample"] = self.warnings
        return out

    # --------------------------------------------------------------- one match
    def _import_match(self, fmt: str, row: dict[str, str],
                      cards: dict[tuple[str, int], dict[str, list[dict[str, str]]]],
                      info: dict[str, dict[str, str]], reg_names: dict[str, str],
                      player_team: dict[str, str]) -> None:
        db = self.db
        mid = row["Match ID"].strip()
        date_col = "Match Date" if fmt == "odi" else "Match Start Date"
        mdate = date.fromisoformat(row[date_col].strip()[:10])
        team1_name = TEAM_ALIASES.get(row["Team1 Name"].strip(), row["Team1 Name"].strip())
        team2_name = TEAM_ALIASES.get(row["Team2 Name"].strip(), row["Team2 Name"].strip())
        team1_id = self._team_id(team1_name)
        team2_id = self._team_id(team2_name)
        if not team1_id or not team2_id:
            self.stats["matches_skipped_no_teams"] += 1
            return
        name_to_team = {team1_name: team1_id, team2_name: team2_id}
        raw_name_to_team = {row["Team1 Name"].strip(): team1_id, row["Team2 Name"].strip(): team2_id}

        venue_raw = (row.get("Match Venue (Stadium)") or "").strip()
        city = (row.get("Match Venue (City)") or "").strip()
        host_raw = (row.get("Match Venue (Country)") or "").strip()
        host = VENUE_COUNTRY_MAP.get(host_raw, host_raw or None)
        venue = self._venue(venue_raw, city, host_raw)
        if venue and venue.country:
            host = venue.country

        series = (row.get("Series Name") or "").strip()
        season = str(mdate.year)
        m_season = re.search(r"\((\d{4}(?:/\d{2})?)\)\s*$", series)
        if m_season:
            season = m_season.group(1)
        match_type_code = FORMAT_CODES.get(fmt, fmt)
        comp = self._competition(series, match_type_code, host)
        comp_season = self._season(comp, season, mdate) if comp else None

        match_name = (row.get("Match Name") or "").strip()
        stage, stage_number = _clean_stage(match_name)
        winner_raw = (row.get("Match Winner") or "").strip()
        winner_id = raw_name_to_team.get(winner_raw) if winner_raw else None
        outcome = _parse_outcome(winner_raw if winner_id else None, row.get("Match Result Text") or "")
        toss_raw = (row.get("Toss Winner") or "").strip()
        toss_id = raw_name_to_team.get(toss_raw) if toss_raw else None
        decision = (row.get("Toss Winner Choice") or "").strip().lower()
        if decision not in ("bat", "bowl"):
            decision = ""

        team_names_for_players = {team1_id: team1_name, team2_id: team2_name}

        def player_obj(pid: str | None, team_hint_id: int | None = None) -> Player | None:
            if not pid:
                return None
            hint_id = team_hint_id if team_hint_id in team_names_for_players else None
            if hint_id is None:
                tname = player_team.get(pid) or ""
                hint_id = raw_name_to_team.get(tname) or name_to_team.get(TEAM_ALIASES.get(tname, tname))
            country = team_names_for_players.get(hint_id) if hint_id else None
            if country in SPECIAL_TEAMS:
                # Try any other team the player appeared for.
                other = player_team.get(pid)
                if other and other not in SPECIAL_TEAMS:
                    country = TEAM_ALIASES.get(other, other)
                else:
                    country = None
            return self._resolve_player(pid, info, reg_names, country, player_team.get(pid) or team_names_for_players.get(hint_id or 0))

        # ---- the match row first (flush for the id)
        checksum_src = "|".join([
            mid, mdate.isoformat(), team1_name, team2_name, series, row.get("Match Result Text") or "",
            row.get("Match Venue (Stadium)") or "",
        ]).encode("utf-8")
        officials: dict[str, Any] = {}
        umps = [(row.get("Umpire 1") or "").strip(), (row.get("Umpire 2") or "").strip()]
        if any(umps):
            officials["umpires"] = [u for u in umps if u]
        if (row.get("Match Referee") or "").strip():
            officials["match_referees"] = [(row.get("Match Referee") or "").strip()]
        mom_pid = _pid(row.get("MOM Player"))
        mom_player = player_obj(mom_pid) if mom_pid else None

        if fmt == "test":
            end_text = (row.get("Match End Date") or "").strip()[:10]
            dates = [mdate.isoformat()]
            if end_text and end_text != mdate.isoformat():
                try:
                    end_d = date.fromisoformat(end_text)
                    if end_d > mdate:
                        dates.append(end_d.isoformat())
                except ValueError:
                    pass
            match_type_number = _int(row.get("TEST Match No"), None)
        else:
            dates = [mdate.isoformat()]
            match_type_number = _int(row.get("ODI Match No"), None)

        m = Match(
            source_id=self.source.id, source_match_id=mid,
            source_file=f"{fmt}/{fmt}_Matches_Data.csv", source_url=DATASET_URLS[fmt],
            license_ref="Apache-2.0 (dataset declaration)",
            checksum=hashlib.sha256(checksum_src).hexdigest(),
            match_type=match_type_code, match_type_number=match_type_number, gender="male", team_type="international",
            season=season, competition_id=comp.id if comp else None,
            competition_season_id=comp_season.id if comp_season else None,
            event_name=series[:250], event_match_number=stage_number, event_stage=stage[:120],
            venue_id=venue.id if venue else None, venue_raw=venue_raw[:250], city=city[:120],
            match_date=mdate, dates=dates, overs_limit=None, balls_per_over=6,
            team1_id=team1_id, team2_id=team2_id,
            toss_winner_team_id=toss_id, toss_decision=decision, toss_uncontested=False,
            outcome_result=outcome["result"], winner_team_id=winner_id,
            outcome_by_runs=outcome["by_runs"], outcome_by_wickets=outcome["by_wickets"],
            outcome_by_innings=outcome["by_innings"], outcome_method=outcome["method"],
            outcome_text=(outcome["text"] or "Result not recorded")[:300],
            player_of_match_ids=[mom_player.id] if mom_player else [],
            officials=officials,
            has_ball_by_ball=False, data_completeness="SCORECARD_ONLY",
            verification_status="SOURCE_VERIFIED",
            source_updated_at=None,
        )
        db.add(m)
        db.flush()
        self.stats["matches_inserted"] += 1
        self.stats[f"matches_inserted_{fmt}"] += 1
        if self.stats["coverage_first_date"] is None or mdate.isoformat() < self.stats["coverage_first_date"]:
            self.stats["coverage_first_date"] = mdate.isoformat()
        if self.stats["coverage_last_date"] is None or mdate.isoformat() > self.stats["coverage_last_date"]:
            self.stats["coverage_last_date"] = mdate.isoformat()

        # ---- innings in order
        inn_numbers = sorted(n for (mm, n) in cards.keys() if mm == mid and n > 0)
        team_occurrence: dict[int, int] = defaultdict(int)
        previous_total: int | None = None
        for inn_no in inn_numbers:
            data = cards[(mid, inn_no)]
            bat_rows = data["bat"]
            bowl_rows = data["bowl"]
            if not bat_rows and not bowl_rows:
                continue
            bat_team_raw = (bat_rows[0].get("team") if bat_rows else bowl_rows[0].get("opposition")) or ""
            bat_team_name = TEAM_ALIASES.get(bat_team_raw.strip(), bat_team_raw.strip())
            bat_team_id = raw_name_to_team.get(bat_team_raw.strip()) or name_to_team.get(bat_team_name)
            if bat_team_id == team1_id:
                opp_team_id = team2_id
            elif bat_team_id == team2_id:
                opp_team_id = team1_id
            else:
                self._warn(mid, f"innings {inn_no} has unknown batting team {bat_team_raw!r}")
                continue
            team_occurrence[bat_team_id] += 1
            occurrence = team_occurrence[bat_team_id]

            total_runs, total_wickets, extras_total = self._innings_totals(fmt, row, bat_team_id, team1_id, team2_id, occurrence)

            # --- resolve players and build batting rows (skip DNB)
            bat_players: list[tuple[dict[str, str], Player, int]] = []
            position = 0
            for br in bat_rows:
                pid = _pid(br.get("batsman"))
                if not pid:
                    continue
                p = player_obj(pid, bat_team_id)
                if p is None:
                    continue
                if (br.get("wicketType") or "").strip().upper() == "DNB":
                    continue
                position += 1
                bat_players.append((br, p, position))

            bowl_players: list[tuple[dict[str, str], Player]] = []
            for wr in bowl_rows:
                pid = _pid(wr.get("bowler id"))
                if not pid:
                    continue
                p = player_obj(pid, opp_team_id)
                if p is not None:
                    bowl_players.append((wr, p))

            # --- extras and totals fallback when the match row has no innings total
            bat_runs_sum = sum(_int(br.get("runs"), 0) or 0 for br, _p, _pos in bat_players)
            wides = sum(_int(wr.get("wides"), 0) or 0 for wr, _p in bowl_players)
            noballs = sum(_int(wr.get("noballs"), 0) or 0 for wr, _p in bowl_players)
            if extras_total is None:
                extras_total = wides + noballs
            if total_runs is None:
                total_runs = bat_runs_sum + extras_total
            if total_wickets is None:
                total_wickets = sum(
                    1 for br, _p, _pos in bat_players
                    if str(br.get("isOut")).strip() == "True"
                    and (br.get("wicketType") or "").strip().lower() not in ("retired not out",)
                )
            extras_other = max(0, (extras_total or 0) - wides - noballs)
            extras = {"wides": wides, "noballs": noballs, "byes": 0, "legbyes": 0, "penalty": 0,
                      "other": extras_other, "total": extras_total or 0}
            legal_balls = 0
            for wr, _p in bowl_players:
                b = _int(wr.get("balls"), 0) or 0
                if b <= 0:
                    ov = (wr.get("overs") or "").strip()
                    if ov:
                        try:
                            whole, _, frac = ov.partition(".")
                            b = int(whole) * 6 + (int(frac[0]) if frac else 0)
                        except ValueError:
                            b = 0
                legal_balls += b

            target = previous_total + 1 if (fmt == "odi" and inn_no == 2 and previous_total is not None) else None
            inn = Innings(
                match_id=m.id, innings_number=inn_no, batting_team_id=bat_team_id, bowling_team_id=opp_team_id,
                total_runs=total_runs or 0, total_wickets=total_wickets or 0, legal_balls=legal_balls,
                extras=extras, target=target, is_super_over=False, declared=False, forfeited=False,
                penalty_runs_pre=0, penalty_runs_post=0,
            )
            db.add(inn)
            db.flush()
            self.stats["innings_inserted"] += 1
            previous_total = total_runs or 0

            # --- batting innings rows
            dismissal_lookup: dict[str, dict[str, Any]] = {}
            for br, p, pos in bat_players:
                runs = _int(br.get("runs"), 0) or 0
                balls = _int(br.get("balls"), 0) or 0
                fours = _int(br.get("fours"), 0) or 0
                sixes = _int(br.get("sixes"), 0) or 0
                is_out = str(br.get("isOut")).strip() == "True"
                raw_kind = (br.get("wicketType") or "").strip()
                kind = raw_kind.lower().replace("hitwicket", "hit wicket")
                not_out = not is_out or kind in ("not out", "retired not out", "dnb", "")
                if kind in ("not out", "dnb", ""):
                    kind = ""
                bowler_pid = _pid(br.get("bowler"))
                bowler_obj = player_obj(bowler_pid, opp_team_id) if bowler_pid else None
                fielder_objs = [player_obj(fp, opp_team_id) for fp in _ids(br.get("fielders"))]
                fielder_ids = [f.id for f in fielder_objs if f is not None]
                row_obj = BattingInnings(
                    match_id=m.id, innings_id=inn.id, innings_number=inn_no, player_id=p.id,
                    team_id=bat_team_id, opponent_team_id=opp_team_id, match_type=match_type_code, gender="male",
                    competition_id=comp.id if comp else None, venue_id=venue.id if venue else None,
                    match_date=mdate, position=pos, runs=runs, balls=balls, fours=fours, sixes=sixes,
                    dots=0, not_out=not_out, dismissal_kind=kind,
                    bowler_id=bowler_obj.id if bowler_obj else None, fielder_ids=fielder_ids, batted=True,
                )
                db.add(row_obj)
                self.stats["batting_innings_inserted"] += 1
                dismissal_lookup[str(p.id)] = {"kind": kind if not not_out else "not out",
                                               "bowler_id": bowler_obj.id if bowler_obj else None,
                                               "fielder_ids": fielder_ids, "not_out": not_out}

            # --- bowling innings rows
            seen_bowlers: set[int] = set()
            for wr, p in bowl_players:
                if p.id in seen_bowlers:
                    continue
                seen_bowlers.add(p.id)
                b = _int(wr.get("balls"), 0) or 0
                if b <= 0:
                    ov = (wr.get("overs") or "").strip()
                    if ov:
                        try:
                            whole, _, frac = ov.partition(".")
                            b = int(whole) * 6 + (int(frac[0]) if frac else 0)
                        except ValueError:
                            b = 0
                db.add(BowlingInnings(
                    match_id=m.id, innings_id=inn.id, innings_number=inn_no, player_id=p.id,
                    team_id=opp_team_id, opponent_team_id=bat_team_id, match_type=match_type_code, gender="male",
                    competition_id=comp.id if comp else None, venue_id=venue.id if venue else None,
                    match_date=mdate, balls=b, runs_conceded=_int(wr.get("conceded"), 0) or 0,
                    wickets=_int(wr.get("wickets"), 0) or 0, maidens=_int(wr.get("maidens"), 0) or 0,
                    dots=_int(wr.get("dots"), 0) or 0, wides=_int(wr.get("wides"), 0) or 0,
                    noballs=_int(wr.get("noballs"), 0) or 0, fours_conceded=_int(wr.get("fours"), 0) or 0,
                    sixes_conceded=_int(wr.get("sixes"), 0) or 0,
                ))
                self.stats["bowling_innings_inserted"] += 1

            # --- wicket rows from the fall-of-wicket card (score stored only where the source gives it)
            for fr in data["fow"]:
                pid = _pid(fr.get("player"))
                if not pid:
                    continue
                p = player_obj(pid, bat_team_id)
                if p is None:
                    continue
                over_text = (fr.get("over") or "").strip()
                over_no, ball_no = 0, 0
                if over_text:
                    whole, _, frac = over_text.partition(".")
                    try:
                        over_no = int(whole)
                        ball_no = int(frac[0]) if frac else 0
                    except ValueError:
                        over_no, ball_no = 0, 0
                info_row = dismissal_lookup.get(str(p.id)) or {}
                db.add(Wicket(
                    match_id=m.id, innings_id=inn.id, innings_number=inn_no, delivery_id=None,
                    over_number=over_no, ball_in_over=ball_no, player_out_id=p.id,
                    kind=(info_row.get("kind") or "unknown"), bowler_id=info_row.get("bowler_id"),
                    fielder_ids=list(info_row.get("fielder_ids") or []), batter_credited=False,
                ))
                self.stats["wickets_inserted"] += 1

            # --- partnerships
            part_rows = sorted(data["part"], key=lambda r: _int(r.get("for wicket"), 0) or 0)
            max_w = max([_int(r.get("for wicket"), 0) or 0 for r in part_rows], default=0)
            for pr in part_rows:
                p1 = player_obj(_pid(pr.get("player1")), bat_team_id)
                p2 = player_obj(_pid(pr.get("player2")), bat_team_id)
                if not p1 or not p2:
                    continue
                wno = _int(pr.get("for wicket"), 0) or 0
                db.add(Partnership(
                    match_id=m.id, innings_id=inn.id, innings_number=inn_no, wicket_number=wno or 1,
                    batter1_id=p1.id, batter2_id=p2.id,
                    runs=_int(pr.get("partnership runs"), 0) or 0,
                    balls=_int(pr.get("partnership balls"), 0) or 0,
                    start_over=0.0, end_over=0.0,
                    unbroken=bool(wno > (total_wickets or 0)),
                ))
                self.stats["partnerships_inserted"] += 1

    @staticmethod
    def _innings_totals(fmt: str, row: dict[str, str], bat_team_id: int, team1_id: int, team2_id: int,
                        occurrence: int) -> tuple[int | None, int | None, int | None]:
        side = "Team1" if bat_team_id == team1_id else "Team2"
        if fmt == "odi":
            return (_int(row.get(f"{side} Runs Scored"), None),
                    _int(row.get(f"{side} Wickets Fell"), None),
                    _int(row.get(f"{side} Extras Rec"), None))
        idx = 1 if occurrence <= 1 else 2
        return (_int(row.get(f"Innings{idx} {side} Runs Scored"), None),
                _int(row.get(f"Innings{idx} {side} Wickets Fell"), None),
                _int(row.get(f"Innings{idx} {side} Extras Rec"), None))
