"""Global Cricket Atlas: country-level cricket summaries with real coordinates."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models import Match, Player, Team, Venue
from app.services.insight_core import coverage_block, player_names

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "geo"


@lru_cache(maxsize=1)
def _country_points() -> dict[str, dict[str, Any]]:
    points: dict[str, dict[str, Any]] = {}
    for name in ("countries.json", "cricket_countries.json"):
        path = DATA_DIR / name
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data if isinstance(data, list) else data.get("countries", [])
        for r in rows:
            lat, lng = r.get("lat"), r.get("lng")
            if lat is None or lng is None:
                continue
            entry = {"lat": float(lat), "lng": float(lng), "region": r.get("region")}
            points.setdefault(r["name"], entry)
            if r.get("name_alt"):
                points.setdefault(r["name_alt"], entry)
    return points


def _teams_in_country(db: Session, country: str) -> list[Team]:
    # National sides carry team_type international; club sides may have a country too.
    return db.query(Team).filter(Team.country == country).all()


def country_profile(db: Session, country: str) -> dict[str, Any]:
    country = (country or "").strip()
    if not country:
        raise BadRequestError("Country name is required")
    teams = _teams_in_country(db, country)
    team_ids = [t.id for t in teams]
    if not teams:
        raise NotFoundError("country", country)
    q = db.query(Match).filter((Match.team1_id.in_(team_ids)) | (Match.team2_id.in_(team_ids)))
    matches = q.all()
    formats: dict[str, int] = {}
    years: dict[int, int] = {}
    for m in matches:
        formats[m.match_type or "unknown"] = formats.get(m.match_type or "unknown", 0) + 1
        if m.match_date:
            years[m.match_date.year] = years.get(m.match_date.year, 0) + 1
    team_stats = []
    for t in teams:
        tm = [m for m in matches if m.team1_id == t.id or m.team2_id == t.id]
        if not tm:
            continue
        wins = sum(1 for m in tm if m.winner_team_id == t.id)
        team_stats.append({
            "team_id": t.id, "name": t.name, "team_type": t.team_type,
            "matches": len(tm), "wins": wins,
            "win_percent": round(100.0 * wins / len(tm), 1) if tm else None,
        })
    team_stats.sort(key=lambda r: -r["matches"])
    venues = (
        db.query(Venue).filter(Venue.country == country).order_by(Venue.name).limit(40).all()
    )
    venue_counts = dict(
        db.query(Match.venue_id, func.count(Match.id)).filter(Match.venue_id.isnot(None))
        .group_by(Match.venue_id).all()
    )
    competitions = (
        db.query(Match.competition_id, func.count(Match.id))
        .filter(Match.competition_id.isnot(None),
                (Match.team1_id.in_(team_ids)) | (Match.team2_id.in_(team_ids)))
        .group_by(Match.competition_id).order_by(func.count(Match.id).desc()).limit(10).all()
    )
    from app.services.insight_core import competition_names
    comp_names = competition_names(db)
    # Notable players: players whose stored country matches, ordered by public profile presence.
    players = (
        db.query(Player.id, func.coalesce(func.nullif(func.trim(Player.full_name), ""), Player.name))
        .filter(Player.country == country).order_by(Player.id).limit(12).all()
    )
    point = _country_points().get(country)
    return {
        "record_type": "OFFICIAL",
        "country": country,
        "coordinates": point,
        "team_count": len([t for t in teams if t.team_type == "international"]),
        "teams": [t for t in team_stats if t["team_type"] == "international"][:10],
        "club_or_other_teams": len([t for t in teams if t.team_type != "international"]),
        "matches": len(matches),
        "formats": formats,
        "year_range": {"first": min(years) if years else None, "last": max(years) if years else None},
        "venues": [{"id": v.id, "name": v.name, "city": v.city, "matches": venue_counts.get(v.id, 0)} for v in venues],
        "competitions": [{"id": cid, "name": comp_names.get(cid, "Unknown"), "matches": int(n)} for cid, n in competitions],
        "players_sample": [{"id": pid, "name": name} for pid, name in players],
        "coverage": coverage_block(db, sample_size=len(matches), has_ball_by_ball=None),
    }


def atlas_list(db: Session) -> dict[str, Any]:
    """Country list with match counts and coordinates for map display."""
    team_rows = db.query(Team.id, Team.country).filter(Team.country.isnot(None)).all()
    by_country: dict[str, list[int]] = {}
    for tid, country in team_rows:
        by_country.setdefault(country, []).append(tid)
    match_rows = db.query(Match.team1_id, Match.team2_id, Match.venue_id).all()
    venue_country = dict(db.query(Venue.id, Venue.country).filter(Venue.country.isnot(None)).all())
    team_country = {tid: country for country, ids in by_country.items() for tid in ids}
    counts: dict[str, int] = {}
    for t1, t2, vid in match_rows:
        for c in {team_country.get(t1), team_country.get(t2), venue_country.get(vid)}:
            if c:
                counts[c] = counts.get(c, 0) + 1
    points = _country_points()
    players = dict(db.query(Player.country, func.count(Player.id)).filter(Player.country.isnot(None)).group_by(Player.country).all())
    out = []
    for country in sorted(counts, key=lambda c: -counts[c]):
        pt = points.get(country)
        if not pt:
            continue
        out.append({
            "country": country, "lat": pt["lat"], "lng": pt["lng"], "region": pt.get("region"),
            "matches": counts[country], "international_teams": len([
                t for t in by_country.get(country, []) if True
            ]), "players": players.get(country, 0),
        })
    return {
        "record_type": "OFFICIAL",
        "countries_with_matches": len(out),
        "countries": out,
        "note": (
            "Each country's match count includes matches where a team or the venue is linked to that "
            "country, so a single match can count for more than one country. Coordinates come from "
            "Natural Earth and a small curated list; they are label points, not venue locations."
        ),
        "coverage": coverage_block(db),
    }
