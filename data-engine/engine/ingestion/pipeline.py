"""Transactional, idempotent ingestion of Cricsheet archives into KRIKORA."""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    BattingInnings,
    BowlingInnings,
    Competition,
    CompetitionSeason,
    DataSource,
    Delivery,
    Innings,
    Match,
    MatchResult,
    Partnership,
    Player,
    PlayerAlias,
    SourceFile,
    SourceImportRun,
    Team,
    Venue,
    Wicket,
)
from app.statistics.engine import (
    analyze_innings,
    format_result_text,
    is_bowler_wicket,
)
from engine.parsers.cricsheet import ParseError, parse_match
from engine.validation.rules import validate_match

_NON_ALNUM = re.compile(r"[^a-z0-9 ]+")
_SPACES = re.compile(r"\s+")


def normalize_name(name: str) -> str:
    text = (name or "").lower().replace(".", " ").replace("-", " ")
    text = _NON_ALNUM.sub(" ", text)
    return _SPACES.sub(" ", text).strip()


def make_checksum(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


_CATALOGUE_LINE = re.compile(
    r"^(\d{4}-\d{2}-\d{2}) - ([^-]+?) - (.*?) - ([^-]+?) - (\d+) - (.+)$"
)


def parse_readme_catalogue(readme: str) -> list[dict[str, Any]]:
    """Parse the match listing at the end of a Cricsheet README.txt.

    Line format: YYYY-MM-DD - team_type - event - gender - match_id - Team A vs Team B
    """
    entries: list[dict[str, Any]] = []
    for line in readme.splitlines():
        m = _CATALOGUE_LINE.match(line.strip())
        if not m:
            continue
        date_s, team_type, event, gender, mid, teams = m.groups()
        entries.append({
            "id": mid.strip(), "date": date_s, "team_type": team_type.strip(),
            "event": event.strip(), "gender": gender.strip(), "teams": teams.strip(),
        })
    return entries


class IngestionStats(dict):
    pass


class IngestionPipeline:
    """Import Cricsheet JSON match files.

    Idempotency: a match file is identified by (source, source_match_id). If the
    stored checksum matches, the match is skipped. If it differs, the match and
    all its child rows are replaced in one transaction.
    """

    def __init__(
        self,
        db: Session,
        source_slug: str = "cricsheet",
        dry_run: bool = False,
        run_type: str = "FULL",
        batch_commit: int = 25,
        limit: int | None = None,
        verbose: bool = True,
        manifest_dir: Path | None = None,
    ) -> None:
        self.db = db
        if manifest_dir is None:
            from app.core.config import get_settings
            manifest_dir = get_settings().manifests_dir
        self.manifest_dir = Path(manifest_dir)
        self.dry_run = dry_run
        self.run_type = run_type
        self.batch_commit = batch_commit
        self.limit = limit
        self.verbose = verbose
        self.source = db.query(DataSource).filter(DataSource.slug == source_slug).one_or_none()
        if self.source is None:
            raise RuntimeError(f"source {source_slug!r} is not in the source registry; run seed-sources first")
        if self.source.status != "APPROVED":
            raise RuntimeError(f"source {source_slug!r} has status {self.source.status}; only APPROVED sources can be ingested")

        self.run: SourceImportRun | None = None
        self.stats = {
            "files_seen": 0, "files_processed": 0, "files_skipped_unchanged": 0,
            "matches_inserted": 0, "matches_updated": 0, "matches_skipped": 0,
            "matches_rejected": 0, "deliveries_inserted": 0,
            "warnings_count": 0, "errors_count": 0,
            "coverage_first_date": None, "coverage_last_date": None,
        }
        self.warnings_log: list[dict[str, Any]] = []
        self.rejections: list[dict[str, Any]] = []
        self._parsed_meta: dict[str, dict[str, Any]] = {}
        self._pending = 0
        self._load_caches()
        if not dry_run:
            self.run = SourceImportRun(
                source_id=self.source.id, run_type=run_type, dry_run=False,
                status="RUNNING", parameters={"limit": limit},
            )
            db.add(self.run)
            db.flush()

    # ------------------------------------------------------------------ caches
    def _load_caches(self) -> None:
        db = self.db
        self.players_by_cid: dict[str, Player] = {p.cricsheet_id: p for p in db.query(Player).filter(Player.cricsheet_id.isnot(None))}
        self.players_by_norm: dict[str, Player] = {p.normalized_name: p for p in db.query(Player)}
        self.teams_by_norm: dict[str, Team] = {t.normalized_name: t for t in db.query(Team)}
        self.venues_by_norm: dict[str, Venue] = {v.normalized_name: v for v in db.query(Venue)}
        self.venues_by_ref: dict[str, Venue] = {}
        for v in self.venues_by_norm.values():
            cid = (v.identifier_sources or {}).get("cricsheet_id")
            if cid:
                self.venues_by_ref[cid] = v
        self.competitions_by_name: dict[str, Competition] = {c.name: c for c in db.query(Competition)}
        self.seasons_by_key: dict[tuple[int, str], CompetitionSeason] = {
            (s.competition_id, s.season): s for s in db.query(CompetitionSeason)
        }
        self.existing_matches: dict[str, tuple[int, str]] = {
            m.source_match_id: (m.id, m.checksum)
            for m in db.query(Match.id, Match.source_match_id, Match.checksum).filter(Match.source_id == self.source.id)
        }
        self.existing_files: set[str] = {
            sha for (sha,) in db.query(SourceFile.sha256).filter(SourceFile.source_id == self.source.id, SourceFile.status == "IMPORTED")
        }

    # ------------------------------------------------------------ entity helpers
    def _resolve_player(self, name: str, cid: str | None) -> Player:
        db = self.db
        norm = normalize_name(name)
        player: Player | None = None
        if cid:
            player = self.players_by_cid.get(cid)
        else:
            player = self.players_by_norm.get(norm)
        if player is None:
            # Never merge two different Cricsheet ids, even with the same name.
            player = Player(
                cricsheet_id=cid, name=name, normalized_name=norm, unique_name=name,
                identifier_sources={"cricsheet": cid} if cid else {"unverified_name": name},
                data_sources=[self.source.slug],
            )
            db.add(player)
            db.flush()
            if cid:
                self.players_by_cid[cid] = player
            self.players_by_norm.setdefault(norm, player if not cid else self.players_by_norm.get(norm, player))
            db.add(PlayerAlias(player_id=player.id, alias=name, normalized_alias=norm, source=self.source.slug, verified=bool(cid)))
        else:
            if name and name != player.name:
                existing_alias = db.query(PlayerAlias.id).filter(
                    PlayerAlias.player_id == player.id,
                    PlayerAlias.normalized_alias == norm,
                    PlayerAlias.source == self.source.slug,
                ).first()
                if not existing_alias:
                    db.add(PlayerAlias(player_id=player.id, alias=name, normalized_alias=norm, source=self.source.slug, verified=True))
            if cid and not player.cricsheet_id:
                player.cricsheet_id = cid
        return player

    def _resolve_team(self, name: str, team_type: str) -> Team:
        norm = normalize_name(name)
        team = self.teams_by_norm.get(norm)
        if team is None:
            team = Team(name=name, normalized_name=norm, team_type=team_type, identifier_sources={"cricsheet": name})
            self.db.add(team)
            self.db.flush()
            self.teams_by_norm[norm] = team
        return team

    def _resolve_venue(self, name: str, registry_id: str | None, city: str) -> Venue | None:
        if not name:
            return None
        norm = normalize_name(name)
        venue = self.venues_by_ref.get(registry_id) if registry_id else None
        if venue is None:
            venue = self.venues_by_norm.get(norm)
        if venue is None:
            venue = Venue(name=name, normalized_name=norm, city=city or None,
                          identifier_sources={"cricsheet_id": registry_id, "cricsheet": name})
            self.db.add(venue)
            self.db.flush()
            self.venues_by_norm[norm] = venue
        else:
            if registry_id and not (venue.identifier_sources or {}).get("cricsheet_id"):
                venue.identifier_sources = {**(venue.identifier_sources or {}), "cricsheet_id": registry_id}
        if registry_id:
            self.venues_by_ref[registry_id] = venue
        return venue

    def _competition_name(self, parsed: dict[str, Any]) -> str:
        if parsed["event_name"]:
            return parsed["event_name"]
        gender = parsed["gender"].capitalize()
        if parsed["team_type"] == "international":
            return f"{gender} {parsed['match_type']} Internationals"
        return f"{gender} {parsed['match_type']} {parsed['team_type'].title()} Matches (no event name)"

    def _resolve_competition(self, parsed: dict[str, Any]) -> Competition:
        name = self._competition_name(parsed)
        comp = self.competitions_by_name.get(name)
        if comp is None:
            comp = Competition(
                name=name, normalized_name=normalize_name(name),
                competition_type=parsed["team_type"], gender=parsed["gender"],
                match_types=[parsed["match_type"]], source_name=self.source.slug,
            )
            self.db.add(comp)
            self.db.flush()
            self.competitions_by_name[name] = comp
        else:
            if parsed["match_type"] not in (comp.match_types or []):
                comp.match_types = list(comp.match_types or []) + [parsed["match_type"]]
            if comp.gender != parsed["gender"]:
                comp.gender = "mixed"
        return comp

    def _resolve_season(self, comp: Competition, season: str, match_date) -> CompetitionSeason:
        key = (comp.id, season)
        cs = self.seasons_by_key.get(key)
        if cs is None:
            cs = CompetitionSeason(competition_id=comp.id, season=season, start_date=match_date, end_date=match_date, matches_count=0)
            self.db.add(cs)
            self.db.flush()
            self.seasons_by_key[key] = cs
        else:
            if cs.start_date is None or match_date < cs.start_date:
                cs.start_date = match_date
            if cs.end_date is None or match_date > cs.end_date:
                cs.end_date = match_date
        return cs

    # ---------------------------------------------------------------- ingest
    def _delete_match(self, match_id: int) -> None:
        db = self.db
        for table in (Wicket, Delivery, Partnership, BattingInnings, BowlingInnings, MatchResult, Innings):
            db.execute(delete(table).where(table.match_id == match_id))
        db.execute(delete(Match).where(Match.id == match_id))

    def _ingest_match(self, parsed: dict[str, Any], checksum: str, filename: str) -> int:
        db = self.db
        existing = self.existing_matches.get(parsed["source_match_id"])
        old_match_id = None
        if existing is not None:
            if existing[1] == checksum:
                self.stats["matches_skipped"] += 1
                return 0
            old_match_id = existing[0]
            self._delete_match(old_match_id)
            self.stats["matches_updated"] += 1
        else:
            self.stats["matches_inserted"] += 1

        # ---- resolve people
        name_to_player: dict[str, Player] = {}
        for name, cid in parsed["people"].items():
            name_to_player[name] = self._resolve_player(name, cid)
        for team_names in parsed["players"].values():
            for name in team_names:
                if name not in name_to_player:
                    name_to_player[name] = self._resolve_player(name, parsed["people"].get(name))
        for inn in parsed["innings"]:
            for d in inn["deliveries"]:
                for key in ("batter", "non_striker", "bowler"):
                    nm = d[key]
                    if nm not in name_to_player:
                        name_to_player[nm] = self._resolve_player(nm, parsed["people"].get(nm))
                for w in d["wickets"]:
                    if w["player_out"] not in name_to_player:
                        name_to_player[w["player_out"]] = self._resolve_player(w["player_out"], parsed["people"].get(w["player_out"]))
                    for fname in w["fielder_names"]:
                        if fname in parsed["people"] and fname not in name_to_player:
                            name_to_player[fname] = self._resolve_player(fname, parsed["people"].get(fname))

        teams = parsed["teams"]
        team_objs = {t: self._resolve_team(t, parsed["team_type"]) for t in teams}
        venue = self._resolve_venue(parsed["venue_raw"], parsed.get("venue_registry_id"), parsed["city"])
        comp = self._resolve_competition(parsed)
        season_obj = self._resolve_season(comp, parsed["season"], parsed["match_date"])
        if old_match_id is None:
            season_obj.matches_count = (season_obj.matches_count or 0) + 1

        winner_name = (parsed.get("outcome") or {}).get("winner")
        result_code, outcome_text = format_result_text(parsed.get("outcome") or {}, teams, winner_name)
        outcome = parsed.get("outcome") or {}
        if outcome.get("result") == "tie":
            result_code = "tie"
        elif outcome.get("result") == "draw":
            result_code = "draw"
        elif outcome.get("result") == "no result":
            result_code = "no_result"
        toss = parsed.get("toss") or {}
        toss_winner = team_objs.get(toss.get("winner")) if toss.get("winner") else None
        winner_team = team_objs.get(winner_name) if winner_name else None
        pom_ids = [name_to_player[n].id for n in parsed.get("player_of_match") or [] if n in name_to_player and name_to_player[n].id]

        has_bbb = any(inn["deliveries"] for inn in parsed["innings"])
        source_url = f"https://cricsheet.org/downloads/ (match {parsed['source_match_id']})"
        match = Match(
            source_id=self.source.id, source_match_id=parsed["source_match_id"], source_file=filename,
            source_url=source_url, license_ref="ODC-By 1.0", checksum=checksum,
            match_type=parsed["match_type"], match_type_number=parsed.get("match_type_number"),
            gender=parsed["gender"], team_type=parsed["team_type"], season=parsed["season"],
            competition_id=comp.id, competition_season_id=season_obj.id,
            event_name=parsed["event_name"], event_match_number=parsed.get("event_match_number"),
            event_stage=parsed.get("event_stage") or "",
            venue_id=venue.id if venue else None, venue_raw=parsed["venue_raw"], city=parsed["city"],
            match_date=parsed["match_date"], dates=parsed["dates"], overs_limit=parsed.get("overs_limit"),
            balls_per_over=parsed["balls_per_over"],
            team1_id=team_objs[teams[0]].id, team2_id=team_objs[teams[1]].id,
            toss_winner_team_id=toss_winner.id if toss_winner else None,
            toss_decision=toss.get("decision") or "", toss_uncontested=bool(toss.get("uncontested")),
            outcome_result=result_code, winner_team_id=winner_team.id if winner_team else None,
            outcome_by_runs=(outcome.get("by") or {}).get("runs"),
            outcome_by_wickets=(outcome.get("by") or {}).get("wickets"),
            outcome_by_innings=(outcome.get("by") or {}).get("innings"),
            outcome_method=outcome.get("method") or "", outcome_text=outcome_text,
            player_of_match_ids=pom_ids, officials=parsed.get("officials") or {},
            has_ball_by_ball=has_bbb,
            data_completeness="BALL_BY_BALL" if has_bbb else "SUMMARY_ONLY",
            verification_status="SOURCE_VERIFIED",
        )
        # Store player_of_match ids only when players were already flushed; newly created players get ids on flush.
        db.flush()
        pom_ids = [name_to_player[n].id for n in parsed.get("player_of_match") or [] if n in name_to_player and name_to_player[n].id]
        match.player_of_match_ids = pom_ids
        db.add(match)
        db.flush()
        db.add(MatchResult(
            match_id=match.id, result=result_code, winner_team_id=winner_team.id if winner_team else None,
            by_runs=match.outcome_by_runs, by_wickets=match.outcome_by_wickets, by_innings=match.outcome_by_innings,
            method=match.outcome_method, text=outcome_text,
        ))

        bpo = parsed["balls_per_over"]
        delivery_rows: list[dict[str, Any]] = []
        wicket_rows: list[dict[str, Any]] = []
        batting_rows: list[dict[str, Any]] = []
        bowling_rows: list[dict[str, Any]] = []
        partnership_rows: list[dict[str, Any]] = []

        for inn in parsed["innings"]:
            batting_team = team_objs[inn["batting_team"]]
            bowling_team = team_objs[inn["bowling_team"]]
            deliveries = inn["deliveries"]
            extras_totals = {"wides": 0, "noballs": 0, "byes": 0, "legbyes": 0, "penalty": 0}
            legal_balls = 0
            total_runs = 0
            total_wickets = 0
            for d in deliveries:
                for k in extras_totals:
                    extras_totals[k] += d["extras"][k]
                ex = d["extras"]
                legal = not ex["wides"] and not ex["noballs"]
                legal_balls += 1 if legal else 0
                total_runs += d["total_runs"]
                if not inn["is_super_over"]:
                    total_wickets += sum(1 for w in d["wickets"] if w["kind"] not in ("retired hurt", "retired not out"))
            total_runs += inn["penalty_runs_pre"] + inn["penalty_runs_post"]
            innings_row = Innings(
                match_id=match.id, innings_number=inn["innings_number"],
                batting_team_id=batting_team.id, bowling_team_id=bowling_team.id,
                total_runs=total_runs, total_wickets=total_wickets, legal_balls=legal_balls,
                extras=extras_totals, target=inn.get("target"), is_super_over=inn["is_super_over"],
                declared=inn["declared"], forfeited=inn["forfeited"],
                penalty_runs_pre=inn["penalty_runs_pre"], penalty_runs_post=inn["penalty_runs_post"],
            )
            db.add(innings_row)
            db.flush()

            for idx, d in enumerate(deliveries):
                ex = d["extras"]
                legal = not ex["wides"] and not ex["noballs"]
                batter_p = name_to_player[d["batter"]]
                non_striker_p = name_to_player[d["non_striker"]]
                bowler_p = name_to_player[d["bowler"]]
                fielder_ids = [name_to_player[n].id for n in d["wickets"][0]["fielder_names"] if n in name_to_player] if d["wickets"] else []
                delivery_rows.append({
                    "match_id": match.id, "innings_id": innings_row.id, "innings_number": inn["innings_number"],
                    "over_number": d["over_number"], "ball_in_over": d["ball_in_over"],
                    "actual_delivery": d.get("actual_delivery"),
                    "batter_id": batter_p.id, "non_striker_id": non_striker_p.id, "bowler_id": bowler_p.id,
                    "batter_runs": d["batter_runs"], "extra_runs": d["extra_runs"], "total_runs": d["total_runs"],
                    "extras": ex, "is_wide": bool(ex["wides"]), "is_noball": bool(ex["noballs"]),
                    "is_bye": bool(ex["byes"]), "is_legbye": bool(ex["legbyes"]), "is_penalty": bool(ex["penalty"]),
                    "is_legal": legal, "fielder_ids": fielder_ids,
                })
                for w in d["wickets"]:
                    out_p = name_to_player[w["player_out"]]
                    w_fielder_ids = [name_to_player[n].id for n in w["fielder_names"] if n in name_to_player]
                    wicket_rows.append({
                        "match_id": match.id, "innings_id": innings_row.id, "innings_number": inn["innings_number"],
                        "delivery_id": None, "over_number": d["over_number"], "ball_in_over": d["ball_in_over"],
                        "player_out_id": out_p.id, "kind": w["kind"], "bowler_id": bowler_p.id,
                        "fielder_ids": w_fielder_ids, "batter_credited": is_bowler_wicket(w["kind"]),
                    })

            if inn["is_super_over"] or not deliveries:
                continue

            # Normalized analysis uses names; map to ids for storage.
            card = analyze_innings(deliveries, bpo)
            for line in card["batting"]:
                p = name_to_player.get(line["player"])
                if p is None or p.id is None:
                    continue
                batting_rows.append({
                    "match_id": match.id, "innings_id": innings_row.id, "innings_number": inn["innings_number"],
                    "player_id": p.id, "team_id": batting_team.id, "opponent_team_id": bowling_team.id,
                    "match_type": parsed["match_type"], "gender": parsed["gender"],
                    "competition_id": comp.id, "venue_id": venue.id if venue else None,
                    "match_date": parsed["match_date"], "position": line["position"],
                    "runs": line["runs"], "balls": line["balls"], "fours": line["fours"], "sixes": line["sixes"],
                    "dots": line["dots"], "not_out": line["not_out"], "dismissal_kind": line["dismissal_kind"],
                    "bowler_id": name_to_player[line["bowler"]].id if line["bowler"] in name_to_player else None,
                    "fielder_ids": [name_to_player[f].id for f in line["fielders"] if f in name_to_player],
                    "batted": True,
                })
            for line in card["bowling"]:
                p = name_to_player.get(line["player"])
                if p is None or p.id is None:
                    continue
                bowling_rows.append({
                    "match_id": match.id, "innings_id": innings_row.id, "innings_number": inn["innings_number"],
                    "player_id": p.id, "team_id": bowling_team.id, "opponent_team_id": batting_team.id,
                    "match_type": parsed["match_type"], "gender": parsed["gender"],
                    "competition_id": comp.id, "venue_id": venue.id if venue else None,
                    "match_date": parsed["match_date"],
                    "balls": line["balls"], "runs_conceded": line["runs_conceded"], "wickets": line["wickets"],
                    "maidens": line["maidens"], "dots": line["dots"], "wides": line["wides"],
                    "noballs": line["noballs"], "fours_conceded": line["fours_conceded"],
                    "sixes_conceded": line["sixes_conceded"],
                })
            for part in card["partnerships"]:
                b1 = name_to_player.get(part["batter1"])
                b2 = name_to_player.get(part["batter2"])
                if b1 is None or b2 is None:
                    continue
                partnership_rows.append({
                    "match_id": match.id, "innings_id": innings_row.id, "innings_number": inn["innings_number"],
                    "wicket_number": part["wicket"], "batter1_id": b1.id, "batter2_id": b2.id,
                    "runs": part["runs"], "balls": part["balls"],
                    "start_over": 0.0, "end_over": 0.0, "unbroken": part["unbroken"],
                })

        total_deliveries = 0
        for table, rows in (
            (Delivery, delivery_rows), (Wicket, wicket_rows), (BattingInnings, batting_rows),
            (BowlingInnings, bowling_rows), (Partnership, partnership_rows),
        ):
            for start in range(0, len(rows), 1000):
                chunk = rows[start:start + 1000]
                db.execute(table.__table__.insert(), chunk)
            if table is Delivery:
                total_deliveries = len(rows)
        self.stats["deliveries_inserted"] += total_deliveries
        self.existing_matches[parsed["source_match_id"]] = (match.id, checksum)
        return total_deliveries

    # ---------------------------------------------------------------- sources
    def _process_json_bytes(self, filename: str, data: bytes, archive_name: str) -> None:
        checksum = make_checksum(data)
        m = re.match(r"^(\d+)\.json$", filename)
        match_id = m.group(1) if m else Path(filename).stem
        if not self.dry_run and checksum in self.existing_files:
            self.stats["files_skipped_unchanged"] += 1
            self.stats["matches_skipped"] += 1
            return
        self.stats["files_processed"] += 1
        try:
            raw = json.loads(data.decode("utf-8"))
            parsed = parse_match(raw, match_id)
            self._parsed_meta[match_id] = {
                "id": match_id, "date": parsed["match_date"].isoformat(), "match_type": parsed["match_type"],
                "team_type": parsed["team_type"], "event": parsed["event_name"], "gender": parsed["gender"],
            }
        except (ParseError, ValueError, KeyError, UnicodeDecodeError) as exc:
            self.stats["matches_rejected"] += 1
            self.stats["errors_count"] += 1
            self.rejections.append({"file": filename, "error": f"parse error: {exc}"})
            return
        validation = validate_match(parsed)
        if validation["warnings"]:
            self.stats["warnings_count"] += len(validation["warnings"])
            if len(self.warnings_log) < 500:
                self.warnings_log.append({"match_id": match_id, "warnings": validation["warnings"][:10]})
        if validation["errors"]:
            self.stats["matches_rejected"] += 1
            self.stats["errors_count"] += len(validation["errors"])
            self.rejections.append({"file": filename, "errors": validation["errors"][:10]})
            return

        md = parsed["match_date"]
        first, last = self.stats["coverage_first_date"], self.stats["coverage_last_date"]
        self.stats["coverage_first_date"] = min(first, md) if first else md
        self.stats["coverage_last_date"] = max(last, md) if last else md

        if self.dry_run:
            self.stats["files_seen"] += 1
            existing = self.existing_matches.get(match_id)
            if existing is None:
                self.stats["matches_inserted"] += 1
            elif existing[1] == checksum:
                self.stats["matches_skipped"] += 1
            else:
                self.stats["matches_updated"] += 1
            self.stats["deliveries_inserted"] += sum(len(i["deliveries"]) for i in parsed["innings"])
            return

        self._ingest_match(parsed, checksum, filename)
        self.stats["files_seen"] += 1
        self.db.add(SourceFile(
            source_id=self.source.id, import_run_id=self.run.id, filename=filename, sha256=checksum,
            size_bytes=len(data), archive_name=archive_name,
            source_url=f"{self.source.official_url.rstrip('/')}/downloads/{archive_name}" if archive_name.endswith(".zip") else self.source.official_url,
            status="IMPORTED", matches_count=1,
        ))
        self.existing_files.add(checksum)
        self._pending += 1
        if self._pending >= self.batch_commit:
            self.db.commit()
            self._pending = 0

    # ------------------------------------------------------------- entrypoints
    def iter_archive(self, path: Path) -> Iterable[tuple[str, bytes, str]]:
        if path.is_dir():
            for f in sorted(path.glob("*.json")):
                yield f.name, f.read_bytes(), ""
            return
        with zipfile.ZipFile(path) as zf:
            names = sorted(n for n in zf.namelist() if n.lower().endswith(".json"))
            for n in names:
                yield Path(n).name, zf.read(n), path.name

    def write_manifest(self, zip_path: Path) -> Path | None:
        """Parse README.txt inside a Cricsheet archive into a catalogue manifest."""
        try:
            with zipfile.ZipFile(zip_path) as zf:
                if "README.txt" not in zf.namelist():
                    return None
                readme = zf.read("README.txt").decode("utf-8", errors="replace")
        except (zipfile.BadZipFile, OSError):
            return None
        entries = parse_readme_catalogue(readme)
        if not entries:
            return None
        self.manifest_dir.mkdir(parents=True, exist_ok=True)
        manifest = {
            "archive": zip_path.name,
            "archive_sha256": make_checksum(zip_path.read_bytes()),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total": len(entries),
            "entries": entries,
        }
        out = self.manifest_dir / f"{zip_path.stem}.json"
        out.write_text(json.dumps(manifest), encoding="utf-8")
        self._last_manifest = out
        return out

    def _enrich_manifest(self, manifest_path: Path) -> None:
        """Add parsed metadata (match_type, event, gender, date) to catalogue entries."""
        if not manifest_path.exists() or not self._parsed_meta:
            return
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return
        changed = False
        for entry in manifest.get("entries", []):
            meta = self._parsed_meta.get(str(entry.get("id")))
            if meta:
                for key in ("match_type", "team_type", "event", "gender", "date"):
                    if meta.get(key):
                        entry[key] = meta[key]
                changed = True
        if changed:
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def run_paths(self, paths: Iterable[Path]) -> dict[str, Any]:
        started = datetime.now(timezone.utc)
        processed = 0
        try:
            for path in paths:
                path = Path(path)
                manifest_out = None
                if path.suffix.lower() == ".zip":
                    manifest_out = self.write_manifest(path)
                for filename, data, archive_name in self.iter_archive(path):
                    self._process_json_bytes(filename, data, archive_name)
                    processed += 1
                    if self.limit and processed >= self.limit:
                        break
                    if self.verbose and processed % 500 == 0:
                        print(f"  ... {processed} files processed, inserted={self.stats['matches_inserted']} skipped={self.stats['matches_skipped']} rejected={self.stats['matches_rejected']}", flush=True)
                if manifest_out is not None and not self.dry_run:
                    self._enrich_manifest(manifest_out)
                if self.limit and processed >= self.limit:
                    break
            if not self.dry_run:
                self.db.commit()
        except Exception as exc:  # keep run record and partial progress
            if not self.dry_run:
                self.db.rollback()
            self.stats["fatal_error"] = str(exc)
            raise
        finally:
            if self.run is not None:
                self.run.finished_at = datetime.now(timezone.utc)
                self.run.status = "COMPLETED_WITH_REJECTIONS" if self.stats["matches_rejected"] else "COMPLETED"
                self.run.files_processed = self.stats["files_processed"]
                self.run.matches_inserted = self.stats["matches_inserted"]
                self.run.matches_updated = self.stats["matches_updated"]
                self.run.matches_skipped = self.stats["matches_skipped"]
                self.run.matches_rejected = self.stats["matches_rejected"]
                self.run.deliveries_inserted = self.stats["deliveries_inserted"]
                self.run.warnings_count = self.stats["warnings_count"]
                self.run.errors_count = self.stats["errors_count"]
                self.rejections = self.rejections[:100]
                self.run.parameters = {**(self.run.parameters or {}), "rejections_sample": self.rejections[:25]}
                self.db.add(self.run)
                if self.source.last_successful_import_at is None or (self.stats["matches_inserted"] + self.stats["matches_updated"]) > 0:
                    self.source.last_successful_import_at = self.run.finished_at
                self.db.commit()
        out = dict(self.stats)
        for key in ("coverage_first_date", "coverage_last_date"):
            if out.get(key) is not None:
                out[key] = out[key].isoformat()
        out["run_id"] = self.run.id if self.run else None
        out["dry_run"] = self.dry_run
        out["duration_seconds"] = round((datetime.now(timezone.utc) - started).total_seconds(), 2)
        out["warnings_sample"] = self.warnings_log[:10]
        out["rejections_sample"] = self.rejections[:10]
        return out
