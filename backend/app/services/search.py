"""Unified search across players, teams, venues, competitions, matches and record topics."""
from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import BattingInnings, Competition, Match, Player, PlayerAlias, Team, Venue

RECORD_TOPICS = [
    {"key": "most_runs", "title": "Most career runs", "keywords": ["most runs", "runs", "leading run scorer", "run scorer"]},
    {"key": "most_wickets", "title": "Most career wickets", "keywords": ["most wickets", "wickets", "leading wicket taker", "wicket taker"]},
    {"key": "highest_scores", "title": "Highest individual scores", "keywords": ["highest score", "highest scores", "highest individual", "biggest innings", "double century"]},
    {"key": "best_bowling", "title": "Best bowling figures in an innings", "keywords": ["best bowling", "best figures", "bowling figures"]},
    {"key": "most_sixes", "title": "Most sixes", "keywords": ["sixes", "most sixes"]},
    {"key": "most_fours", "title": "Most fours", "keywords": ["fours", "most fours"]},
    {"key": "most_hundreds", "title": "Most hundreds", "keywords": ["hundreds", "centuries", "most hundreds"]},
    {"key": "most_fifties", "title": "Most fifties", "keywords": ["fifties", "most fifties"]},
    {"key": "most_ducks", "title": "Most ducks", "keywords": ["ducks", "most ducks"]},
    {"key": "most_catches", "title": "Most catches", "keywords": ["catches", "most catches"]},
    {"key": "most_stumpings", "title": "Most stumpings", "keywords": ["stumpings", "most stumpings"]},
    {"key": "most_player_of_match", "title": "Most player of the match awards", "keywords": ["player of the match", "man of the match", "player of match"]},
    {"key": "highest_team_totals", "title": "Highest team totals", "keywords": ["team totals", "highest team total", "highest total", "biggest total"]},
    {"key": "biggest_wins_runs", "title": "Biggest wins by runs", "keywords": ["biggest win", "biggest wins", "win by runs"]},
    {"key": "biggest_wins_wickets", "title": "Biggest wins by wickets", "keywords": ["win by wickets"]},
]


def unified_search(db: Session, q: str, limit: int = 5) -> dict[str, Any]:
    text = (q or "").strip()
    if not text:
        return {"query": q, "groups": {"players": [], "teams": [], "venues": [], "competitions": [], "matches": [], "records": []}}
    like = f"%{text.lower()}%"
    terms = [f"%{t}%" for t in text.lower().split() if t]

    # Players: match name, full name or verified aliases
    alias_ids = {pid for (pid,) in db.query(PlayerAlias.player_id).filter(PlayerAlias.normalized_alias.like(like)).limit(200)}
    p_conds = [func.lower(Player.name).like(like), func.lower(func.coalesce(Player.full_name, '')).like(like)]
    if alias_ids:
        p_conds.append(Player.id.in_(alias_ids))
    candidates = db.query(Player).filter(or_(*p_conds)).limit(300).all()
    if len(terms) > 1:
        seen = {p.id for p in candidates}
        for term in terms:
            more = db.query(Player).filter(or_(func.lower(Player.name).like(term),
                                               func.lower(func.coalesce(Player.full_name, '')).like(term))).limit(100).all()
            candidates += [p for p in more if p.id not in seen]
            seen.update(p.id for p in more)

    def _name_score(p: Player) -> int:
        first = text.lower()
        full = (p.full_name or "").strip().lower()
        short = (p.name or "").strip().lower()
        if full and full == first:
            return 0
        if full and full.startswith(first):
            return 1
        if short == first:
            return 2
        if short.startswith(first):
            return 3
        if full and first in full:
            return 4
        if first in short:
            return 5
        return 6

    cand_ids = [p.id for p in candidates]
    innings_by: dict[int, int] = {}
    if cand_ids:
        innings_by = dict(
            db.query(BattingInnings.player_id, func.count(BattingInnings.id))
            .filter(BattingInnings.player_id.in_(cand_ids))
            .group_by(BattingInnings.player_id).all()
        )
    players = sorted(candidates, key=lambda p: (_name_score(p), -int(innings_by.get(p.id, 0)), 0 if (p.full_name or "").strip() else 1, p.name or ""))[:limit]

    teams = db.query(Team).filter(func.lower(Team.name).like(like)).order_by(Team.name.asc()).limit(limit).all()
    venues = db.query(Venue).filter(func.lower(Venue.name).like(like)).order_by(Venue.name.asc()).limit(limit).all()
    comps = db.query(Competition).filter(func.lower(Competition.name).like(like)).order_by(Competition.name.asc()).limit(limit).all()

    # Matches: by source id or by both team names appearing in the query
    match_conds = [Match.source_match_id == text]
    team_hits = db.query(Team).filter(or_(*[func.lower(Team.name).like(f"%{t}%") for t in text.split() or [text]])).limit(4).all()
    team_ids = [t.id for t in team_hits]
    if len(team_ids) >= 2:
        for i in range(len(team_ids)):
            for j in range(i + 1, len(team_ids)):
                a, b = team_ids[i], team_ids[j]
                match_conds.append(or_(
                    (Match.team1_id == a) & (Match.team2_id == b),
                    (Match.team1_id == b) & (Match.team2_id == a),
                ))
    matches = db.query(Match).filter(or_(*match_conds)).order_by(Match.match_date.desc()).limit(limit).all() if len(match_conds) > 0 else []
    match_items = []
    if matches:
        tnames = dict(db.query(Team.id, Team.name).all())
        for m in matches:
            match_items.append({
                "id": m.id, "source_match_id": m.source_match_id, "match_date": m.match_date.isoformat(),
                "match_type": m.match_type, "gender": m.gender,
                "title": f"{tnames.get(m.team1_id)} vs {tnames.get(m.team2_id)}",
                "outcome_text": m.outcome_text,
            })

    text_l = text.lower()
    record_items = []
    for topic in RECORD_TOPICS:
        if any(k in text_l or text_l in k for k in topic["keywords"]):
            record_items.append({"key": topic["key"], "title": topic["title"], "endpoint": f"/api/v1/records/{topic['key']}"})

    return {
        "query": q,
        "groups": {
            "players": [{"id": p.id, "name": p.name, "full_name": p.full_name,
                         "display_name": (p.full_name or "").strip() or p.name,
                         "cricsheet_id": p.cricsheet_id,
                         "country": p.country, "photo_url": p.photo_url} for p in players],
            "teams": [{"id": t.id, "name": t.name, "team_type": t.team_type, "country": t.country} for t in teams],
            "venues": [{"id": v.id, "name": v.name, "city": v.city} for v in venues],
            "competitions": [{"id": c.id, "name": c.name, "match_types": c.match_types} for c in comps],
            "matches": match_items,
            "records": record_items,
        },
    }
