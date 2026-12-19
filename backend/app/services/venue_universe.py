"""Stadium Universe: venue profiles, comparisons and venue-level intelligence."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import BattingInnings, BowlingInnings, Innings, Match, Team, Venue
from app.services.insight_core import MIN_MATCHES_FOR_VENUE, coverage_block, player_names, team_names
from app.statistics.engine import balls_to_overs

VENUE_METRIC_NOTE = (
    "Venue labels use the stored first-innings average and sample size. A venue is called "
    "high- or low-scoring only when it has at least {n} first innings and its average is at "
    "least 10% away from the in-scope mean. This is a description of results, not a pitch report."
).format(n=MIN_MATCHES_FOR_VENUE)


def _venue_or_404(db: Session, venue_id: int) -> Venue:
    v = db.get(Venue, venue_id)
    if v is None:
        raise NotFoundError("venue", venue_id)
    return v


def venue_profile(db: Session, venue_id: int) -> dict[str, Any]:
    v = _venue_or_404(db, venue_id)
    matches = db.query(Match).filter(Match.venue_id == venue_id).all()
    total = len(matches)
    first_innings = (
        db.query(Innings.total_runs, Innings.total_wickets, Innings.legal_balls)
        .join(Match, Match.id == Innings.match_id)
        .filter(Match.venue_id == venue_id, Innings.innings_number == 1).all()
    )
    avgs = [r[0] for r in first_innings]
    mean_first = sum(avgs) / len(avgs) if avgs else None
    formats: dict[str, int] = {}
    for m in matches:
        formats[m.match_type or "unknown"] = formats.get(m.match_type or "unknown", 0) + 1
    teams = team_names(db)
    wins: dict[int, int] = {}
    played: dict[int, int] = {}
    for m in matches:
        for tid in (m.team1_id, m.team2_id):
            if tid:
                played[tid] = played.get(tid, 0) + 1
        if m.winner_team_id:
            wins[m.winner_team_id] = wins.get(m.winner_team_id, 0) + 1
    team_records = sorted(
        ({"team_id": tid, "team_name": teams.get(tid, "Unknown"), "played": played[tid],
          "wins": wins.get(tid, 0), "win_percent": round(100.0 * wins.get(tid, 0) / played[tid], 1)}
         for tid in played), key=lambda r: (-r["played"], -r["wins"]))[:10]

    top_scores = (
        db.query(Innings.total_runs, Innings.total_wickets, Innings.legal_balls, Innings.batting_team_id, Match.id, Match.match_date)
        .join(Match, Match.id == Innings.match_id)
        .filter(Match.venue_id == venue_id).order_by(Innings.total_runs.desc()).limit(5).all()
    )
    low_scores = (
        db.query(Innings.total_runs, Innings.total_wickets, Innings.legal_balls, Innings.batting_team_id, Match.id, Match.match_date)
        .join(Match, Match.id == Innings.match_id)
        .filter(Match.venue_id == venue_id, Innings.legal_balls >= 60).order_by(Innings.total_runs.asc()).limit(5).all()
    )

    bat = (
        db.query(BattingInnings.player_id, func.sum(BattingInnings.runs), func.count(BattingInnings.id),
                 func.sum(BattingInnings.balls))
        .join(Match, Match.id == BattingInnings.match_id)
        .filter(Match.venue_id == venue_id).group_by(BattingInnings.player_id)
        .order_by(func.sum(BattingInnings.runs).desc()).limit(5).all()
    )
    bowl = (
        db.query(BowlingInnings.player_id, func.sum(BowlingInnings.wickets), func.count(BowlingInnings.id),
                 func.sum(BowlingInnings.runs_conceded), func.sum(BowlingInnings.balls))
        .join(Match, Match.id == BowlingInnings.match_id)
        .filter(Match.venue_id == venue_id).group_by(BowlingInnings.player_id)
        .order_by(func.sum(BowlingInnings.wickets).desc()).limit(5).all()
    )
    bat_names = player_names(db, [r[0] for r in bat])
    bowl_names = player_names(db, [r[0] for r in bowl])

    label = "insufficient_sample"
    if len(avgs) >= MIN_MATCHES_FOR_VENUE and mean_first is not None:
        all_venue_means = (
            db.query(func.avg(Innings.total_runs))
            .join(Match, Match.id == Innings.match_id)
            .filter(Match.venue_id.isnot(None), Innings.innings_number == 1)
            .group_by(Match.venue_id).all()
        )
        scope_mean = sum(float(r[0]) for r in all_venue_means) / len(all_venue_means) if all_venue_means else mean_first
        if mean_first > scope_mean * 1.10:
            label = "higher_scoring"
        elif mean_first < scope_mean * 0.90:
            label = "lower_scoring"
        else:
            label = "typical"

    return {
        "record_type": "OFFICIAL",
        "venue": {
            "id": v.id, "name": v.name, "city": v.city, "country": v.country,
            "coordinates_available": False,
            "coordinates_note": "Venue coordinates are not stored in this dataset, so no venue map pin is shown.",
        },
        "matches_played": total,
        "formats": formats,
        "first_innings": {
            "count": len(avgs),
            "average": round(mean_first, 2) if mean_first is not None else None,
            "highest": max(avgs) if avgs else None, "lowest": min(avgs) if avgs else None,
        },
        "scoring_label": label,
        "scoring_note": VENUE_METRIC_NOTE,
        "team_records": team_records,
        "highest_totals": [
            {"team": teams.get(int(r[3]), "Unknown"), "runs": int(r[0]), "wickets": int(r[1]),
             "overs": balls_to_overs(int(r[2])), "match_id": int(r[4]),
             "date": r[5].isoformat() if r[5] else None} for r in top_scores
        ],
        "lowest_totals": [
            {"team": teams.get(int(r[3]), "Unknown"), "runs": int(r[0]), "wickets": int(r[1]),
             "overs": balls_to_overs(int(r[2])), "match_id": int(r[4]),
             "date": r[5].isoformat() if r[5] else None} for r in low_scores
        ],
        "batting_leaders": [
            {"player_id": int(r[0]), "player_name": bat_names.get(int(r[0]), "Unknown"),
             "runs": int(r[1] or 0), "innings": int(r[2] or 0), "balls": int(r[3] or 0),
             "strike_rate": round(100.0 * (r[1] or 0) / r[3], 2) if r[3] else None} for r in bat
        ],
        "bowling_leaders": [
            {"player_id": int(r[0]), "player_name": bowl_names.get(int(r[0]), "Unknown"),
             "wickets": int(r[1] or 0), "innings": int(r[2] or 0), "runs_conceded": int(r[3] or 0),
             "balls": int(r[4] or 0),
             "economy": round(6.0 * (r[3] or 0) / r[4], 2) if r[4] else None} for r in bowl
        ],
        "coverage": coverage_block(db, sample_size=total, has_ball_by_ball=None),
    }


def compare_venues(db: Session, venue_ids: list[int]) -> dict[str, Any]:
    if not 2 <= len(venue_ids) <= 4:
        from app.core.errors import BadRequestError
        raise BadRequestError("Compare between 2 and 4 venues")
    out = []
    for vid in venue_ids:
        p = venue_profile(db, vid)
        out.append({
            "venue_id": p["venue"]["id"], "name": p["venue"]["name"], "city": p["venue"]["city"],
            "country": p["venue"]["country"], "matches": p["matches_played"],
            "formats": p["formats"], "first_innings_average": p["first_innings"]["average"],
            "highest": p["first_innings"]["highest"], "lowest": p["first_innings"]["lowest"],
            "first_innings_count": p["first_innings"]["count"], "scoring_label": p["scoring_label"],
        })
    return {
        "record_type": "OFFICIAL",
        "venues": out,
        "note": (
            "Averages are compared only where the first-innings sample is adequate. "
            "Venues with fewer innings are shown but not labelled."
        ),
    }


def venue_search(db: Session, query: str, country: str | None = None, limit: int = 20) -> dict[str, Any]:
    q = db.query(Venue)
    if query:
        like = f"%{query.strip()}%"
        q = q.filter(Venue.name.ilike(like) | Venue.city.ilike(like) | Venue.country.ilike(like))
    if country:
        q = q.filter(Venue.country == country)
    total = q.count()
    rows = q.order_by(Venue.name).limit(limit).all()
    counts = dict(
        db.query(Match.venue_id, func.count(Match.id)).filter(Match.venue_id.isnot(None))
        .group_by(Match.venue_id).all()
    )
    return {
        "total": total,
        "venues": [{"id": v.id, "name": v.name, "city": v.city, "country": v.country,
                    "matches": counts.get(v.id, 0)}
                   for v in rows],
    }
