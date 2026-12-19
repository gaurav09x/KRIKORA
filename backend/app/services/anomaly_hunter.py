"""Statistical Anomaly Hunter: reproducible discoveries from stored records.

Each discovery is computed from a named query, has a minimum sample rule,
and carries the exact supporting record ids so it can be recalculated.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Integer, and_, case, func
from sqlalchemy.orm import Session

from app.models import BattingInnings, BowlingInnings, Delivery, Innings, Match, Wicket
from app.services.insight_core import (
    ENGINE_VERSION,
    MIN_BALLS_FOR_RATE,
    MIN_DELIVERIES_FOR_ANOMALY,
    coverage_block,
    player_names,
    team_names,
)

DISCOVERY_VERSION = "1.0.0"


def _pct(sorted_values: list[float], p: float) -> float | None:
    if not sorted_values:
        return None
    idx = int(p * len(sorted_values))
    idx = max(0, min(len(sorted_values) - 1, idx))
    return sorted_values[idx]


def runs_vs_wickets_outliers(db: Session, fmt: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Bowling innings with unusually high wicket counts relative to runs conceded.

    Z-score of wickets-per-innings within the format, for bowlers who bowled at
    least 2 overs in that innings. Wickets are the counted event, so the
    baseline is the mean wickets per qualifying bowling innings.
    """
    conds = [BowlingInnings.balls >= 12]
    if fmt:
        conds.append(Match.match_type == fmt)
    rows = (
        db.query(BowlingInnings.id, BowlingInnings.player_id, BowlingInnings.match_id,
                 BowlingInnings.wickets, BowlingInnings.runs_conceded, BowlingInnings.balls,
                 BowlingInnings.match_date, Match.match_type)
        .join(Match, Match.id == BowlingInnings.match_id)
        .filter(*conds)
        .all()
    )
    if len(rows) < MIN_DELIVERIES_FOR_ANOMALY:
        return []
    values = [int(r.wickets) for r in rows]
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    sd = var ** 0.5
    if sd == 0:
        return []
    names = player_names(db, [int(r.player_id) for r in rows])
    out = []
    for r in rows:
        z = (int(r.wickets) - mean) / sd
        # A conservative outlier threshold: at least 5 wickets and z >= 4.
        if int(r.wickets) >= 5 and z >= 4:
            out.append({
                "discovery_type": "bowling_outlier",
                "title": f"{names.get(int(r.player_id), 'Unknown')} took {int(r.wickets)}/{int(r.runs_conceded)}",
                "explanation": (
                    f"{int(r.wickets)} wickets in {int(r.balls) / 6:.1f} overs is {z:.1f} standard deviations "
                    f"above the mean of {mean:.2f} wickets per qualifying innings in this scope."
                ),
                "entity": {"type": "player", "id": int(r.player_id), "name": names.get(int(r.player_id), "Unknown")},
                "supporting_records": {"bowling_innings_id": int(r.id), "match_id": int(r.match_id)},
                "statistics": {"wickets": int(r.wickets), "runs_conceded": int(r.runs_conceded),
                               "balls": int(r.balls), "z_score": round(z, 2),
                               "baseline_mean_wickets": round(mean, 2), "baseline_std": round(sd, 2)},
                "sample_size": len(rows), "baseline": {"format": r.match_type, "scope": "all qualifying innings"},
                "match_id": int(r.match_id), "date": r.match_date.isoformat() if r.match_date else None,
            })
    out.sort(key=lambda x: -x["statistics"]["z_score"])
    return out[:limit]


def high_score_share_outliers(db: Session, fmt: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Batting innings that hold an unusual share of the match's runs for their team."""
    from sqlalchemy import select
    team_totals = (
        db.query(
            Innings.id.label("innings_id"),
            Innings.match_id,
            Innings.batting_team_id,
            func.coalesce(func.sum(Innings.total_runs), 0).label("team_runs"),
        )
        .group_by(Innings.id, Innings.match_id, Innings.batting_team_id)
        .subquery()
    )
    conds = [BattingInnings.runs >= 50, team_totals.c.team_runs >= 100]
    if fmt:
        conds.append(Match.match_type == fmt)
    rows = (
        db.query(BattingInnings.id, BattingInnings.player_id, BattingInnings.match_id, BattingInnings.runs,
                 BattingInnings.balls, BattingInnings.match_date, team_totals.c.team_runs, Match.match_type)
        .join(team_totals, team_totals.c.innings_id == BattingInnings.innings_id)
        .join(Match, Match.id == BattingInnings.match_id)
        .filter(*conds)
        .all()
    )
    if len(rows) < 500:
        return []
    shares = [(int(r.runs) * 100.0 / int(r.team_runs), r) for r in rows]
    values = sorted(s for s, _r in shares)
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    sd = var ** 0.5
    if sd == 0:
        return []
    names = player_names(db, [int(r.player_id) for r in rows])
    out = []
    for share, r in shares:
        z = (share - mean) / sd
        if int(r.balls) >= 25 and share >= 70 and z >= 4:
            out.append({
                "discovery_type": "single_innings_run_share",
                "title": f"{names.get(int(r.player_id), 'Unknown')} scored {int(r.runs)} of {int(r.team_runs)} team runs",
                "explanation": (
                    f"The innings is {share:.1f}% of the team total, {z:.1f} standard deviations above the "
                    f"mean share for 50+ scores in matches where the team made 100+."
                ),
                "entity": {"type": "player", "id": int(r.player_id), "name": names.get(int(r.player_id), "Unknown")},
                "supporting_records": {"batting_innings_id": int(r.id), "match_id": int(r.match_id)},
                "statistics": {"runs": int(r.runs), "team_runs": int(r.team_runs), "share_percent": round(share, 2),
                               "z_score": round(z, 2), "baseline_mean_share": round(mean, 2), "baseline_std": round(sd, 2)},
                "sample_size": len(rows), "baseline": {"scope": "50+ innings in completed team totals"},
                "match_id": int(r.match_id), "date": r.match_date.isoformat() if r.match_date else None,
            })
    out.sort(key=lambda x: -x["statistics"]["z_score"])
    return out[:limit]


def venue_high_scoring(db: Session, fmt: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Venues whose average first-innings total is a percentile outlier (min 30 innings)."""
    conds = [Innings.innings_number == 1]
    if fmt:
        conds.append(Match.match_type == fmt)
    rows = (
        db.query(Match.venue_id, func.avg(Innings.total_runs), func.count(Innings.id), func.count(func.distinct(Innings.match_id)))
        .join(Match, Match.id == Innings.match_id)
        .filter(Match.venue_id.isnot(None), *conds)
        .group_by(Match.venue_id)
        .having(func.count(Innings.id) >= 30)
        .all()
    )
    if len(rows) < 20:
        return []
    from app.models import Venue
    vnames = dict(db.query(Venue.id, Venue.name).all())
    values = sorted(float(r[1]) for r in rows)
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    sd = var ** 0.5 or 1.0
    # 90th percentile of venue first-innings averages in scope.
    cutoff = _pct(values, 0.90)
    out = []
    for vid, avg_runs, inns, matches in rows:
        if float(avg_runs) >= (cutoff or 0) and (float(avg_runs) - mean) / sd >= 1.5:
            out.append({
                "discovery_type": "high_scoring_venue",
                "title": f"{vnames.get(int(vid), 'Unknown venue')} averages {float(avg_runs):.1f} in the first innings",
                "explanation": (
                    f"Across {int(inns)} first innings, the average total is in the top 10% of venues in scope "
                    f"({(float(avg_runs) - mean) / sd:.1f} SD above the venue mean). This is a descriptive pattern, not a pitch verdict."
                ),
                "entity": {"type": "venue", "id": int(vid), "name": vnames.get(int(vid), "Unknown venue")},
                "supporting_records": {"venue_id": int(vid), "via": "first-innings totals by venue"},
                "statistics": {"average_first_innings": round(float(avg_runs), 2), "innings": int(inns),
                               "matches": int(matches), "z_score": round((float(avg_runs) - mean) / sd, 2),
                               "venue_mean_in_scope": round(mean, 2), "p90_cutoff": round(float(cutoff or 0), 2)},
                "sample_size": int(inns), "baseline": {"format": fmt, "scope": "venues with 30+ first innings"},
                "match_id": None, "date": None,
            })
    out.sort(key=lambda x: -x["statistics"]["average_first_innings"])
    return out[:limit]


def dot_ball_outliers(db: Session, fmt: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Batters with unusually high or low dot-ball share, from deliveries (min 300 balls)."""
    conds = [Delivery.innings_number <= 2, Delivery.is_wide.is_(False)]
    if fmt:
        conds.append(Match.match_type == fmt)
    rows = (
        db.query(Delivery.batter_id, func.count(Delivery.id),
                 func.coalesce(func.sum(case((Delivery.batter_runs == 0, 1), else_=0)), 0).label("dots"))
        .join(Match, Match.id == Delivery.match_id)
        .filter(*conds).group_by(Delivery.batter_id).having(func.count(Delivery.id) >= 300).all()
    )
    if len(rows) < 50:
        return []
    shares = {int(r[0]): (int(r[2]) * 100.0 / int(r[1]), int(r[1]), int(r[2])) for r in rows}
    values = sorted(v[0] for v in shares.values())
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    sd = var ** 0.5
    if sd == 0:
        return []
    names = player_names(db, list(shares))
    out = []
    for pid, (share, balls, dots) in shares.items():
        z = (share - mean) / sd
        if abs(z) >= 2.5:
            direction = "lowest" if z < 0 else "highest"
            out.append({
                "discovery_type": f"{direction}_dot_ball_share",
                "title": f"{names.get(pid, 'Unknown')} has a {share:.1f}% dot-ball share",
                "explanation": (
                    f"Over {balls} balls faced, {dots} were dots ({share:.1f}%). That is {abs(z):.1f} SD "
                    f"{'below' if z < 0 else 'above'} the mean of batters with 300+ balls ({mean:.1f}%)."
                ),
                "entity": {"type": "player", "id": pid, "name": names.get(pid, "Unknown")},
                "supporting_records": {"player_id": pid, "deliveries": balls},
                "statistics": {"dot_share_percent": round(share, 2), "balls_faced": balls, "dots": dots,
                               "z_score": round(z, 2), "baseline_mean_percent": round(mean, 2), "baseline_std": round(sd, 2)},
                "sample_size": balls, "baseline": {"format": fmt, "scope": "batters with 300+ balls"},
                "match_id": None, "date": None,
            })
    out.sort(key=lambda x: -abs(x["statistics"]["z_score"]))
    return out[:limit]


DETECTORS = {
    "bowling_outlier": runs_vs_wickets_outliers,
    "single_innings_run_share": high_score_share_outliers,
    "high_scoring_venue": venue_high_scoring,
    "dot_ball_share": dot_ball_outliers,
}


def discoveries(db: Session, category: str | None = None, fmt: str | None = None, limit: int = 8) -> dict[str, Any]:
    keys = [category] if category else list(DETECTORS)
    items: list[dict[str, Any]] = []
    for key in keys:
        fn = DETECTORS.get(key)
        if fn is None:
            continue
        for item in fn(db, fmt, limit):
            item["category"] = key
            item["method"] = {
                "bowling_outlier": "Z-score of wickets per innings (balls >= 12) against all qualifying innings; reported when wickets >= 5 and z >= 4.",
                "single_innings_run_share": "Z-score of batter share of team runs (50+ scores, team 100+) against the in-scope distribution; reported at z >= 4 and share >= 70%.",
                "high_scoring_venue": "Venue first-innings average (30+ innings) above the 90th percentile and z >= 1.5 against venue averages.",
                "dot_ball_share": "Z-score of dot-ball share over 300+ balls faced; reported at |z| >= 2.5.",
            }[key]
            item["version"] = DISCOVERY_VERSION
            item["engine_version"] = ENGINE_VERSION
            item["created_at"] = datetime.now(timezone.utc).isoformat()
            item["coverage"] = {
                "record_type": "OFFICIAL", "sample_size": item.get("sample_size"),
                "note": "Recompute with the same method and scope. Numbers may change as new matches are imported.",
            }
            items.append(item)
    return {
        "record_type": "OFFICIAL",
        "format": fmt,
        "category": category,
        "available_categories": list(DETECTORS),
        "discoveries": items,
        "methodology_note": (
            "Discoveries are statistical outliers inside the stored dataset only. They are not "
            "statements about cricket history, and small scopes change the baseline."
        ),
        "coverage": coverage_block(db),
    }
