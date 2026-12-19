"""Records Explorer: progression, rarity, longest-standing records and record watch.

Everything is recomputed from stored innings. A "record" here means the
leading stored value within the reported scope. The dataset is not the whole
history of cricket, so leading values are labelled "leading stored", not
"world record", unless the scope is stated.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import Integer, and_, case, func
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError
from app.models import BattingInnings, BowlingInnings, Innings, Match, Player, Team
from app.services.insight_core import coverage_block, player_names, team_names

# Supported progression categories: key -> (label, model, value column, filter)
PROGRESSION_CATEGORIES = {
    "highest_individual_score": {
        "label": "Highest individual innings", "model": BattingInnings, "column": "runs",
        "description": "Leading single-innings score in the selected scope.",
    },
    "highest_team_total": {
        "label": "Highest team innings total", "model": Innings, "column": "total_runs",
        "description": "Leading team innings total in the selected scope.",
    },
    "most_hundreds": {
        "label": "Most hundreds (career)", "model": BattingInnings, "column": "runs",
        "description": "Career hundreds in the selected scope.",
    },
    "most_wickets": {
        "label": "Most wickets (career)", "model": BowlingInnings, "column": "wickets",
        "description": "Career wickets in the selected scope.",
    },
    "best_bowling": {
        "label": "Best bowling in an innings", "model": BowlingInnings, "column": "wickets",
        "description": "Most wickets in a single innings, fewest runs conceded as tie-breaker.",
    },
}


# --------------------------------------------------------------------------
# Progression timeline
# --------------------------------------------------------------------------
def record_progression(
    db: Session,
    category: str = "highest_individual_score",
    fmt: str | None = None,
    gender: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict[str, Any]:
    if category not in PROGRESSION_CATEGORIES:
        raise BadRequestError(f"Unsupported category. Choose from: {', '.join(PROGRESSION_CATEGORIES)}")
    spec = PROGRESSION_CATEGORIES[category]
    model = spec["model"]
    conds: list[Any] = []
    if fmt:
        conds.append(Match.match_type == fmt)
    if gender:
        conds.append(Match.gender == gender)
    if date_from:
        conds.append(Match.match_date >= date_from)
    if date_to:
        conds.append(Match.match_date <= date_to)

    if category in ("highest_individual_score", "highest_team_total"):
        return _progression_single(db, category, spec, model, conds)
    if category == "most_hundreds":
        return _progression_career(db, "hundreds", conds)
    if category == "most_wickets":
        return _progression_career(db, "wickets", conds)
    return _progression_best_bowling(db, conds)


def _progression_single(db: Session, category: str, spec: dict[str, Any], model, conds: list[Any]) -> dict[str, Any]:
    # Candidate = the best value in the scope, then walk its date backward to
    # find the previous holder, so the timeline only shows genuine changes.
    if model is BattingInnings:
        base = (
            db.query(BattingInnings.runs.label("value"), BattingInnings.match_date.label("d"),
                     BattingInnings.match_id, BattingInnings.player_id.label("entity_id"),
                     BattingInnings.not_out)
            .join(Match, Match.id == BattingInnings.match_id)
            .filter(*conds)
        )
        def _name(entity_id: int) -> str:
            return player_names(db, [entity_id]).get(entity_id, "Unknown")
        entity_type = "player"
    else:
        base = (
            db.query(Innings.total_runs.label("value"), Match.match_date.label("d"),
                     Innings.match_id, Innings.batting_team_id.label("entity_id"))
            .join(Match, Match.id == Innings.match_id)
            .filter(*conds, Innings.innings_number <= 4)
        )
        def _name(entity_id: int) -> str:
            return team_names(db).get(entity_id, "Unknown")
        entity_type = "team"

    rows = base.all()
    # Sort in Python: date ascending, then value descending, so ties are stable.
    rows = sorted(rows, key=lambda r: (r.d, -int(r.value or 0)))
    progression = []
    best = -1
    for r in rows:
        v = int(r.value or 0)
        if v > best:
            progression.append({
                "value": v, "date": r.d.isoformat() if r.d else None,
                "match_id": r.match_id, "entity_id": r.entity_id,
                "entity_name": _name(int(r.entity_id)),
                "previous_value": best if best >= 0 else None,
            })
            best = v
    # Trim: keep the last 12 changes for payload size.
    shown = progression[-12:]
    return {
        "category": category, "label": spec["label"], "description": spec["description"],
        "record_type": "OFFICIAL",
        "changes": shown,
        "total_changes": len(progression),
        "current": progression[-1] if progression else None,
        "entity_type": entity_type,
        "note": (
            "Each entry is a new leading stored value. The list shows the latest 12 "
            "changes; earlier changes exist in the dataset."
        ),
        "coverage": coverage_block(db, sample_size=len(rows)),
    }


def _progression_career(db: Session, metric: str, conds: list[Any]) -> dict[str, Any]:
    # Career totals cannot be reconstructed exactly per date without re-aggregating
    # every day. Instead report the current leaderboard with the date each player
    # reached their total so the user can see who leads.
    if metric == "hundreds":
        q = (
            db.query(BattingInnings.player_id, func.count(BattingInnings.id).label("value"),
                     func.min(BattingInnings.match_date).label("first"))
            .join(Match, Match.id == BattingInnings.match_id)
            .filter(BattingInnings.runs >= 100, *conds)
            .group_by(BattingInnings.player_id)
            .order_by(func.count(BattingInnings.id).desc())
            .limit(10)
        )
    else:
        q = (
            db.query(BowlingInnings.player_id, func.coalesce(func.sum(BowlingInnings.wickets), 0).label("value"),
                     func.min(BowlingInnings.match_date).label("first"))
            .join(Match, Match.id == BowlingInnings.match_id)
            .filter(*conds)
            .group_by(BowlingInnings.player_id)
            .having(func.coalesce(func.sum(BowlingInnings.wickets), 0) > 0)
            .order_by(func.coalesce(func.sum(BowlingInnings.wickets), 0).desc())
            .limit(10)
        )
    rows = q.all()
    names = player_names(db, [int(r[0]) for r in rows])
    return {
        "category": "most_hundreds" if metric == "hundreds" else "most_wickets",
        "label": "Most hundreds (career)" if metric == "hundreds" else "Most wickets (career)",
        "record_type": "OFFICIAL",
        "leaders": [
            {"entity_id": int(r[0]), "entity_name": names.get(int(r[0]), "Unknown"),
             "value": int(r[1]), "first_date": r[2].isoformat() if r[2] else None}
            for r in rows
        ],
        "note": (
            "Career totals are end-of-career aggregates. A date-by-date progression would "
            "need one re-aggregation per match day, so only the current leaders are shown."
        ),
        "coverage": coverage_block(db),
    }


def _progression_best_bowling(db: Session, conds: list[Any]) -> dict[str, Any]:
    rows = (
        db.query(BowlingInnings.wickets, BowlingInnings.runs_conceded, BowlingInnings.match_date,
                 BowlingInnings.match_id, BowlingInnings.player_id)
        .join(Match, Match.id == BowlingInnings.match_id)
        .filter(*conds)
        .order_by(BowlingInnings.wickets.desc(), BowlingInnings.runs_conceded.asc(),
                  BowlingInnings.match_date.asc())
        .limit(15)
        .all()
    )
    names = player_names(db, [int(r[4]) for r in rows])
    return {
        "category": "best_bowling", "label": "Best bowling in an innings", "record_type": "OFFICIAL",
        "leaders": [
            {"wickets": int(r[0]), "runs_conceded": int(r[1]), "figures": f"{int(r[0])}/{int(r[1])}",
             "date": r[2].isoformat() if r[2] else None, "match_id": r[3],
             "entity_id": int(r[4]), "entity_name": names.get(int(r[4]), "Unknown")}
            for r in rows
        ],
        "note": "Ordered by wickets, then fewest runs conceded, then earliest date.",
        "coverage": coverage_block(db),
    }


# --------------------------------------------------------------------------
# Rarity
# --------------------------------------------------------------------------
RARITY_EVENTS = {
    "century": {"label": "Century (100+ runs in an innings)"},
    "five_wicket_haul": {"label": "Five or more wickets in an innings"},
    "duck": {"label": "Duck (dismissed for 0)"},
    "thirty_plus": {"label": "Score of 30 or more"},
    "twenty_plus_batting_and_2_wickets": {"label": "20+ runs and 2+ wickets in the same match"},
    "hat_trick_ball": {"label": "Three wickets in three consecutive balls (from stored deliveries)"},
}


def rarity(db: Session, event: str, fmt: str | None = None, gender: str | None = None) -> dict[str, Any]:
    if event not in RARITY_EVENTS:
        raise BadRequestError(f"Unsupported event. Choose from: {', '.join(RARITY_EVENTS)}")
    mconds = []
    if fmt:
        mconds.append(Match.match_type == fmt)
    if gender:
        mconds.append(Match.gender == gender)

    match_count = db.query(func.count(Match.id)).filter(*mconds).scalar() or 0
    innings_count = (
        db.query(func.count(Innings.id)).join(Match, Match.id == Innings.match_id)
        .filter(*mconds, Innings.innings_number <= 2).scalar() or 0
    )

    if event == "century":
        rows = (
            db.query(BattingInnings.player_id, func.count(BattingInnings.id))
            .join(Match, Match.id == BattingInnings.match_id)
            .filter(BattingInnings.runs >= 100, *mconds)
            .group_by(BattingInnings.player_id).all()
        )
        occurrences = int(sum(c for _p, c in rows))
        players = len(rows)
    elif event == "five_wicket_haul":
        rows = (
            db.query(BowlingInnings.player_id, func.count(BowlingInnings.id))
            .join(Match, Match.id == BowlingInnings.match_id)
            .filter(BowlingInnings.wickets >= 5, *mconds)
            .group_by(BowlingInnings.player_id).all()
        )
        occurrences = int(sum(c for _p, c in rows))
        players = len(rows)
    elif event == "duck":
        rows = (
            db.query(BattingInnings.player_id, func.count(BattingInnings.id))
            .join(Match, Match.id == BattingInnings.match_id)
            .filter(BattingInnings.runs == 0, BattingInnings.not_out.is_(False), *mconds)
            .group_by(BattingInnings.player_id).all()
        )
        occurrences = int(sum(c for _p, c in rows))
        players = len(rows)
    elif event == "thirty_plus":
        rows = (
            db.query(BattingInnings.player_id, func.count(BattingInnings.id))
            .join(Match, Match.id == BattingInnings.match_id)
            .filter(BattingInnings.runs >= 30, *mconds)
            .group_by(BattingInnings.player_id).all()
        )
        occurrences = int(sum(c for _p, c in rows))
        players = len(rows)
    elif event == "twenty_plus_batting_and_2_wickets":
        bat = (
            db.query(BattingInnings.match_id, BattingInnings.player_id,
                     func.sum(BattingInnings.runs).label("runs"))
            .join(Match, Match.id == BattingInnings.match_id)
            .filter(*mconds).group_by(BattingInnings.match_id, BattingInnings.player_id)
            .having(func.sum(BattingInnings.runs) >= 20).subquery()
        )
        bowl = (
            db.query(BowlingInnings.match_id, BowlingInnings.player_id,
                     func.sum(BowlingInnings.wickets).label("wkts"))
            .join(Match, Match.id == BowlingInnings.match_id)
            .filter(*mconds).group_by(BowlingInnings.match_id, BowlingInnings.player_id)
            .having(func.sum(BowlingInnings.wickets) >= 2).subquery()
        )
        rows = (
            db.query(bat.c.player_id, func.count().label("c"))
            .join(bowl, and_(bowl.c.match_id == bat.c.match_id, bowl.c.player_id == bat.c.player_id))
            .group_by(bat.c.player_id).all()
        )
        occurrences = int(sum(int(r[1]) for r in rows))
        players = len(rows)
    else:  # hat_trick_ball from deliveries: bowler wickets on 3 consecutive legal balls
        occurrences, players = _hat_tricks(db, mconds)

    rate = (occurrences * 100.0 / innings_count) if innings_count else None
    return {
        "event": event, "label": RARITY_EVENTS[event]["label"], "record_type": "OFFICIAL",
        "scope": {"format": fmt, "gender": gender},
        "occurrences": occurrences,
        "players": players,
        "qualifying_matches": int(match_count),
        "qualifying_innings": int(innings_count),
        "per_100_innings": round(rate, 3) if rate is not None else None,
        "qualifying_sample_adequate": int(innings_count) >= 1000,
        "note": (
            "Rarity is measured only against the stored dataset in this scope. "
            "It is not a statement about all cricket ever played."
        ),
        "coverage": coverage_block(db),
    }


def _hat_tricks(db: Session, mconds: list[Any]) -> tuple[int, int]:
    from app.models import Delivery, Wicket

    # Consecutive legal balls bowled by one bowler that are all credited wickets.
    wk = (
        db.query(Wicket.match_id, Wicket.innings_id, Wicket.bowler_id, Wicket.over_number, Wicket.ball_in_over)
        .join(Match, Match.id == Wicket.match_id)
        .filter(Wicket.batter_credited.is_(True), *mconds)
        .all()
    )
    if not wk:
        return 0, 0
    # For each bowler/innings, look at delivery sequence positions of legal balls.
    by_key: dict[tuple[int, int, int], list[tuple[int, int]]] = {}
    for mid, iid, bid, ov, bi in wk:
        by_key.setdefault((int(mid), int(iid), int(bid)), []).append((int(ov), int(bi)))
    hat_players: set[int] = set()
    count = 0
    for (mid, iid, bid), balls in by_key.items():
        if len(balls) < 3:
            continue
        deliveries = (
            db.query(Delivery.over_number, Delivery.ball_in_over, Delivery.is_legal)
            .filter(Delivery.innings_id == iid, Delivery.bowler_id == bid)
            .order_by(Delivery.over_number, Delivery.ball_in_over).all()
        )
        legal_positions = [(int(o), int(b)) for o, b, legal in deliveries if legal]
        index = {(o, b): i for i, (o, b) in enumerate(legal_positions)}
        positions = sorted(index[p] for p in balls if p in index)
        run = 1
        for i in range(1, len(positions)):
            if positions[i] == positions[i - 1] + 1:
                run += 1
                if run == 3:
                    count += 1
                    hat_players.add(bid)
                    break
            else:
                run = 1
    return count, len(hat_players)


# --------------------------------------------------------------------------
# Longest-standing records
# --------------------------------------------------------------------------
def longest_standing(db: Session, fmt: str | None = None, limit: int = 15) -> dict[str, Any]:
    """For each supported record, when the leading value was set and how long it has stood."""
    mconds = [Match.match_type == fmt] if fmt else []
    now = datetime.now(timezone.utc).date()
    items: list[dict[str, Any]] = []

    # Highest individual score in the scope.
    row = (
        db.query(BattingInnings.runs, BattingInnings.not_out, BattingInnings.match_date,
                 BattingInnings.player_id, BattingInnings.match_id)
        .join(Match, Match.id == BattingInnings.match_id)
        .filter(*mconds)
        .order_by(BattingInnings.runs.desc(), BattingInnings.match_date.asc())
        .first()
    )
    if row:
        names = player_names(db, [int(row[3])])
        items.append({
            "record": "highest_individual_score", "label": "Highest individual innings",
            "value": int(row[0]), "entity_name": names.get(int(row[3]), "Unknown"),
            "entity_id": int(row[3]), "set_on": row[2].isoformat() if row[2] else None,
            "match_id": int(row[4]),
            "years_standing": round((now - row[2]).days / 365.25, 1) if row[2] else None,
        })
    # Highest team total.
    row2 = (
        db.query(Innings.total_runs, Match.match_date, Innings.batting_team_id, Innings.match_id)
        .join(Match, Match.id == Innings.match_id)
        .filter(*mconds, Innings.innings_number <= 4)
        .order_by(Innings.total_runs.desc(), Match.match_date.asc())
        .first()
    )
    if row2:
        items.append({
            "record": "highest_team_total", "label": "Highest team innings total",
            "value": int(row2[0]), "entity_name": team_names(db).get(int(row2[2]), "Unknown"),
            "entity_id": int(row2[2]), "set_on": row2[1].isoformat() if row2[1] else None,
            "match_id": int(row2[3]),
            "years_standing": round((now - row2[1]).days / 365.25, 1) if row2[1] else None,
        })
    # Best bowling innings.
    row3 = (
        db.query(BowlingInnings.wickets, BowlingInnings.runs_conceded, BowlingInnings.match_date,
                 BowlingInnings.player_id, BowlingInnings.match_id)
        .join(Match, Match.id == BowlingInnings.match_id)
        .filter(*mconds)
        .order_by(BowlingInnings.wickets.desc(), BowlingInnings.runs_conceded.asc(),
                 BowlingInnings.match_date.asc())
        .first()
    )
    if row3:
        names = player_names(db, [int(row3[3])])
        items.append({
            "record": "best_bowling", "label": "Best bowling in an innings",
            "value": f"{int(row3[0])}/{int(row3[1])}", "entity_name": names.get(int(row3[3]), "Unknown"),
            "entity_id": int(row3[3]), "set_on": row3[2].isoformat() if row3[2] else None,
            "match_id": int(row3[4]),
            "years_standing": round((now - row3[2]).days / 365.25, 1) if row3[2] else None,
        })
    items.sort(key=lambda x: -(x["years_standing"] or 0))
    return {
        "record_type": "OFFICIAL",
        "format": fmt,
        "records": items[:limit],
        "note": (
            "\"Years standing\" is measured from the date the leading stored value was set. "
            "The date is the match date; where a match spans several days, the start date is used."
        ),
        "coverage": coverage_block(db),
    }


# --------------------------------------------------------------------------
# Record watch (projected milestones, clearly labelled)
# --------------------------------------------------------------------------
MILESTONES_RUNS = [1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000, 11000, 12000,
                   13000, 14000, 15000]
MILESTONES_WICKETS = [100, 200, 300, 400, 500, 600, 700, 800, 900, 1000]


def record_watch(db: Session, fmt: str | None = None, limit: int = 20) -> dict[str, Any]:
    """Players close to the next round career milestone. Projections are not achievements."""
    conds = [Match.match_type == fmt] if fmt else []
    bat = (
        db.query(BattingInnings.player_id, func.coalesce(func.sum(BattingInnings.runs), 0).label("runs"),
                 func.count(BattingInnings.id).label("innings"))
        .join(Match, Match.id == BattingInnings.match_id)
        .filter(*conds)
        .group_by(BattingInnings.player_id).all()
    )
    bowl = (
        db.query(BowlingInnings.player_id, func.coalesce(func.sum(BowlingInnings.wickets), 0).label("wkts"))
        .join(Match, Match.id == BowlingInnings.match_id)
        .filter(*conds).group_by(BowlingInnings.player_id).all()
    )
    names = player_names(db, list({int(r[0]) for r in bat} | {int(r[0]) for r in bowl}))
    out = []
    for pid, runs, innings in bat:
        runs_i = int(runs or 0)
        if runs_i <= 0:
            continue
        nxt = next((m for m in MILESTONES_RUNS if m > runs_i), None)
        if nxt is None:
            continue
        gap = nxt - runs_i
        if gap <= nxt * 0.15:      # within 15% of the milestone
            recent = _recent_runs_per_innings(db, int(pid), fmt)
            out.append({
                "player_id": int(pid), "player_name": names.get(int(pid), "Unknown"),
                "metric": "runs", "current": runs_i, "milestone": nxt, "remaining": gap,
                "innings": int(innings), "status": "PROJECTED",
                "recent_runs_per_innings": recent,
                "estimated_innings_to_milestone": (round(gap / recent, 1) if recent and recent > 0 else None),
                "note": "Projection only. Not an achievement; form assumptions are not certain.",
            })
    for pid, wkts in bowl:
        wk = int(wkts or 0)
        if wk <= 0:
            continue
        nxt = next((m for m in MILESTONES_WICKETS if m > wk), None)
        if nxt is None:
            continue
        gap = nxt - wk
        if gap <= nxt * 0.15:
            recent = _recent_wickets_per_innings(db, int(pid), fmt)
            out.append({
                "player_id": int(pid), "player_name": names.get(int(pid), "Unknown"),
                "metric": "wickets", "current": wk, "milestone": nxt, "remaining": gap,
                "status": "PROJECTED",
                "recent_wickets_per_innings": recent,
                "estimated_innings_to_milestone": (round(gap / recent, 1) if recent and recent > 0 else None),
                "note": "Projection only. Not an achievement; form assumptions are not certain.",
            })
    out.sort(key=lambda x: (x["remaining"] / max(1, x["milestone"])))
    return {
        "record_type": "OFFICIAL",
        "format": fmt,
        "watch": out[:limit],
        "projection_method": (
            "Estimated innings to the next round milestone = remaining divided by the "
            "player's runs (or wickets) per innings over their last 20 innings in scope. "
            "This is a projection, not a prediction of a specific match."
        ),
        "milestones_used": {"runs": MILESTONES_RUNS, "wickets": MILESTONES_WICKETS},
        "coverage": coverage_block(db),
    }


def _recent_runs_per_innings(db: Session, player_id: int, fmt: str | None) -> float | None:
    conds = [BattingInnings.player_id == player_id]
    if fmt:
        conds.append(BattingInnings.match_type == fmt)
    rows = (
        db.query(BattingInnings.runs)
        .join(Match, Match.id == BattingInnings.match_id)
        .filter(*conds)
        .order_by(Match.match_date.desc()).limit(20).all()
    )
    if not rows:
        return None
    return round(sum(int(r[0]) for r in rows) / len(rows), 2)


def _recent_wickets_per_innings(db: Session, player_id: int, fmt: str | None) -> float | None:
    conds = [BowlingInnings.player_id == player_id]
    if fmt:
        conds.append(BowlingInnings.match_type == fmt)
    rows = (
        db.query(BowlingInnings.wickets)
        .join(Match, Match.id == BowlingInnings.match_id)
        .filter(*conds)
        .order_by(Match.match_date.desc()).limit(20).all()
    )
    if not rows:
        return None
    return round(sum(int(r[0]) for r in rows) / len(rows), 2)
