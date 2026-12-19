"""Shared statistical foundation for every KRIKORA insight feature.

All new features (Player DNA, Detective, Rivalry, Records, Anomalies, Atlas,
Daily, Graph, Archaeology, Simulator, Dream XI) read their numbers through
this module so a run total, an average or a coverage label means the same
thing on every screen.

Definitions are documented in docs/STATISTICS_METHODOLOGY.md.

Key rules enforced here:

* Metrics are computed from stored rows (innings, deliveries, wickets).
  Nothing is estimated.
* Every result carries a `coverage` block with data source, date range and
  sample size, so a small sample can never look like a complete record.
* Official (Cricsheet, historical scorecards) and community records are never
  combined. `record_type` states which one a payload came from.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Iterable

from sqlalchemy import Integer, func
from sqlalchemy.orm import Session

from app.models import (
    Competition,
    DataSource,
    Delivery,
    Match,
    Player,
    Team,
    Venue,
    Wicket,
)
from app.statistics.engine import (
    balls_to_overs,
    batting_average,
    bowling_average,
    bowling_strike_rate,
    economy_rate,
    strike_rate,
)

# Minimum sample sizes used to stop tiny samples producing "records".
MIN_INNINGS_FOR_AVERAGE = 20       # matches existing rate-metric rule in stats_queries
MIN_BALLS_FOR_RATE = 30            # balls for strike-rate / economy style stats
MIN_DELIVERIES_FOR_ANOMALY = 30
MIN_MATCHES_FOR_VENUE = 10
MIN_MATCHES_FOR_H2H = 5
MIN_INNINGS_FOR_PROFILE = 5

ENGINE_VERSION = "1.0.0"
METRIC_VERSION = "1.0.0"

# Metric catalogue: name -> unit, definition, minimum sample.
METRIC_DEFINITIONS: dict[str, dict[str, Any]] = {
    "runs": {"unit": "runs", "definition": "Sum of runs scored by the batter in stored batting innings.", "minimum_sample": 1},
    "batting_average": {"unit": "runs per dismissal", "definition": "Runs divided by dismissals (innings minus not-outs).", "minimum_sample": MIN_INNINGS_FOR_AVERAGE},
    "strike_rate": {"unit": "runs per 100 balls", "definition": "Runs x 100 divided by balls faced. Wide deliveries are not counted as balls faced.", "minimum_sample": MIN_INNINGS_FOR_AVERAGE},
    "high_score": {"unit": "runs", "definition": "Highest single-innings runs. A star marks not out.", "minimum_sample": 1},
    "hundreds": {"unit": "innings", "definition": "Innings with 100 runs or more.", "minimum_sample": 1},
    "fifties": {"unit": "innings", "definition": "Innings with 50 to 99 runs.", "minimum_sample": 1},
    "ducks": {"unit": "innings", "definition": "Innings dismissed for 0 runs.", "minimum_sample": 1},
    "boundary_percentage": {"unit": "% of runs", "definition": "(4s x 4 + 6s x 6) x 100 divided by runs scored.", "minimum_sample": MIN_INNINGS_FOR_AVERAGE},
    "dot_ball_percentage": {"unit": "% of balls", "definition": "Balls faced with 0 batter runs x 100 divided by balls faced.", "minimum_sample": MIN_INNINGS_FOR_AVERAGE},
    "wickets": {"unit": "wickets", "definition": "Wickets credited to the bowler (bowled, caught, lbw, stumped, hit wicket, caught and bowled).", "minimum_sample": 1},
    "economy": {"unit": "runs per over", "definition": "Runs conceded x 6 divided by legal balls bowled. Byes and leg-byes are not charged to the bowler.", "minimum_sample": MIN_BALLS_FOR_RATE},
    "bowling_average": {"unit": "runs per wicket", "definition": "Runs conceded divided by wickets taken.", "minimum_sample": MIN_BALLS_FOR_RATE},
    "bowling_strike_rate": {"unit": "balls per wicket", "definition": "Legal balls bowled divided by wickets taken.", "minimum_sample": MIN_BALLS_FOR_RATE},
    "phase_runs": {"unit": "runs", "definition": "Batter runs in deliveries of a format's phase (powerplay, middle, death). Ball-by-ball data only.", "minimum_sample": MIN_BALLS_FOR_RATE},
    "phase_economy": {"unit": "runs per over", "definition": "Runs conceded by the bowler in a format's phase per over. Ball-by-ball data only.", "minimum_sample": MIN_BALLS_FOR_RATE},
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def iso(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


# --------------------------------------------------------------------------
# Provenance block
# --------------------------------------------------------------------------
def coverage_block(
    db: Session,
    date_from: date | None = None,
    date_to: date | None = None,
    *,
    sample_size: int | None = None,
    has_ball_by_ball: bool | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """Standard provenance description attached to every analytical payload."""
    q = db.query(func.min(Match.match_date), func.max(Match.match_date), func.count(Match.id))
    if date_from is not None:
        q = q.filter(Match.match_date >= date_from)
    if date_to is not None:
        q = q.filter(Match.match_date <= date_to)
    if has_ball_by_ball is True:
        q = q.filter(Match.has_ball_by_ball.is_(True))
    elif has_ball_by_ball is False:
        q = q.filter(Match.has_ball_by_ball.is_(False))
    first, last, count = q.first() or (None, None, 0)

    sources = db.query(DataSource).order_by(DataSource.id).all()
    block: dict[str, Any] = {
        "record_type": "OFFICIAL",
        "date_range": {"first": iso(first), "last": iso(last)},
        "matches_in_scope": int(count or 0),
        "sources": [
            {"slug": s.slug, "name": s.name, "license": s.license_name,
             "status": getattr(s, "status", None)}
            for s in sources
        ],
        "generated_at": utc_now_iso(),
        "engine_version": ENGINE_VERSION,
        "metric_version": METRIC_VERSION,
    }
    if sample_size is not None:
        block["sample_size"] = sample_size
    if has_ball_by_ball is not None:
        block["ball_by_ball_only"] = has_ball_by_ball
    if note:
        block["note"] = note
    return block


def metric_definitions(names: Iterable[str]) -> dict[str, dict[str, Any]]:
    return {n: METRIC_DEFINITIONS[n] for n in names if n in METRIC_DEFINITIONS}


# --------------------------------------------------------------------------
# Entity lookups
# --------------------------------------------------------------------------
def player_names(db: Session, ids: Iterable[int]) -> dict[int, str]:
    """Player id -> full display name. Uses the stored full name when it exists."""
    ids = [int(i) for i in ids if i is not None]
    if not ids:
        return {}
    rows = db.query(Player.id, Player.full_name, Player.name).filter(Player.id.in_(set(ids))).all()
    out: dict[int, str] = {}
    for pid, full, short in rows:
        name = (full or "").strip() or (short or "").strip()
        if name:
            out[int(pid)] = name
    return out


def team_names(db: Session) -> dict[int, str]:
    return dict(db.query(Team.id, Team.name).all())


def competition_names(db: Session) -> dict[int, str]:
    return dict(db.query(Competition.id, Competition.name).all())


def venue_names(db: Session) -> dict[int, str]:
    return dict(db.query(Venue.id, Venue.name).all())


# --------------------------------------------------------------------------
# Canonical rate fields
# --------------------------------------------------------------------------
def batting_rate_fields(runs: int, balls: int, not_outs: int, innings: int) -> dict[str, Any]:
    dismissals = max(0, innings - not_outs)
    return {
        "innings": innings, "runs": runs, "balls_faced": balls, "not_outs": not_outs,
        "dismissals": dismissals,
        "average": batting_average(runs, dismissals),
        "strike_rate": strike_rate(runs, balls),
    }


def bowling_rate_fields(balls: int, runs_conceded: int, wickets: int) -> dict[str, Any]:
    return {
        "balls": balls, "overs": balls_to_overs(balls), "runs_conceded": runs_conceded,
        "wickets": wickets,
        "average": bowling_average(runs_conceded, wickets),
        "economy": economy_rate(runs_conceded, balls),
        "strike_rate": bowling_strike_rate(balls, wickets),
    }


# --------------------------------------------------------------------------
# Delivery-level phase splits
# --------------------------------------------------------------------------
PHASE_ORDER = ["powerplay", "middle", "death"]
PHASE_FORMATS = ("T20", "IT20", "ODI", "ODM")


def _phase_for_over(over: int, ranges: list[tuple[str, int, int | None]]) -> str | None:
    for name, start, end in ranges:
        if over >= start and (end is None or over <= end):
            return name
    return None


def batting_phase_split(db: Session, player_id: int, match_type: str | None = None) -> list[dict[str, Any]]:
    """Batting runs and strike rate by phase, from ball-by-ball deliveries only."""
    from app.statistics.engine import phases_for_format

    if match_type and match_type not in PHASE_FORMATS:
        return []
    formats = [match_type] if match_type else list(PHASE_FORMATS)
    out: list[dict[str, Any]] = []
    for fmt in formats:
        ranges = phases_for_format(fmt)
        if not ranges:
            continue
        rows = (
            db.query(
                Delivery.over_number,
                func.coalesce(func.sum(Delivery.batter_runs), 0),
                func.count(Delivery.id),
            )
            .join(Match, Match.id == Delivery.match_id)
            .filter(
                Delivery.batter_id == player_id,
                Match.match_type == fmt,
                Delivery.is_wide.is_(False),   # a wide is not a ball faced
                Delivery.innings_number <= 2,
            )
            .group_by(Delivery.over_number)
            .all()
        )
        per_phase: dict[str, dict[str, int]] = {}
        for over, runs, balls in rows:
            phase = _phase_for_over(int(over), ranges)
            if not phase:
                continue
            slot = per_phase.setdefault(phase, {"runs": 0, "balls": 0})
            slot["runs"] += int(runs or 0)
            slot["balls"] += int(balls or 0)
        for name in PHASE_ORDER:
            slot = per_phase.get(name)
            if slot:
                out.append({
                    "format": fmt, "phase": name, "runs": slot["runs"], "balls_faced": slot["balls"],
                    "strike_rate": strike_rate(slot["runs"], slot["balls"]),
                })
    return out


def bowling_phase_split(db: Session, player_id: int, match_type: str | None = None) -> list[dict[str, Any]]:
    """Bowling figures by phase, from ball-by-ball deliveries only."""
    from app.statistics.engine import phases_for_format

    if match_type and match_type not in PHASE_FORMATS:
        return []
    formats = [match_type] if match_type else list(PHASE_FORMATS)
    out: list[dict[str, Any]] = []
    for fmt in formats:
        ranges = phases_for_format(fmt)
        if not ranges:
            continue
        # Runs conceded by the bowler: batter runs + wides + no-balls. Byes and
        # leg-byes are not charged to the bowler, so they are left out.
        wides = func.coalesce(func.cast(Delivery.extras["wides"].as_integer(), Integer), 0)
        noballs = func.coalesce(func.cast(Delivery.extras["noballs"].as_integer(), Integer), 0)
        rows = (
            db.query(
                Delivery.over_number,
                func.coalesce(func.sum(Delivery.batter_runs + wides + noballs), 0),
                func.coalesce(func.sum(func.cast(Delivery.is_legal.is_(True), Integer)), 0),
            )
            .join(Match, Match.id == Delivery.match_id)
            .filter(
                Delivery.bowler_id == player_id,
                Match.match_type == fmt,
                Delivery.innings_number <= 2,
            )
            .group_by(Delivery.over_number)
            .all()
        )
        wicket_rows = (
            db.query(Wicket.over_number, func.count(Wicket.id))
            .join(Match, Match.id == Wicket.match_id)
            .filter(
                Wicket.bowler_id == player_id,
                Match.match_type == fmt,
                Wicket.batter_credited.is_(True),
            )
            .group_by(Wicket.over_number)
            .all()
        )
        wickets_by_over = {int(ov): int(c) for ov, c in wicket_rows}
        per_phase: dict[str, dict[str, int]] = {}
        for over, conceded, balls in rows:
            phase = _phase_for_over(int(over), ranges)
            if not phase:
                continue
            slot = per_phase.setdefault(phase, {"balls": 0, "runs_conceded": 0, "wickets": 0})
            slot["balls"] += int(balls or 0)
            slot["runs_conceded"] += int(conceded or 0)
            slot["wickets"] += wickets_by_over.get(int(over), 0)
        for name in PHASE_ORDER:
            slot = per_phase.get(name)
            if slot:
                out.append({
                    "format": fmt, "phase": name, "balls": slot["balls"],
                    "overs": balls_to_overs(slot["balls"]),
                    "runs_conceded": slot["runs_conceded"], "wickets": slot["wickets"],
                    "economy": economy_rate(slot["runs_conceded"], slot["balls"]),
                    "average": bowling_average(slot["runs_conceded"], slot["wickets"]),
                })
    return out
