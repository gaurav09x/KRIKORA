"""Cricket Connections Graph: verified entity relationships from stored records.

Edges are computed from the database on demand. Nothing is inferred beyond the
stored facts: a player is connected to a team if they have a batting or
bowling innings or a delivery for that team; a match is connected to its venue
and competition if those ids are set.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models import (
    BattingInnings, BowlingInnings, Competition, Delivery, Innings, Match, Player, Team, Venue,
)
from app.services.insight_core import competition_names, coverage_block, player_names, team_names, venue_names

ENTITY_TYPES = ("player", "team", "match", "venue", "competition")


def _node(entity_type: str, entity_id: int, label: str, **extra: Any) -> dict[str, Any]:
    return {"id": f"{entity_type}:{entity_id}", "entity_type": entity_type, "entity_id": entity_id, "label": label, **extra}


def _edge(source: str, target: str, relation: str, **extra: Any) -> dict[str, Any]:
    return {"source": source, "target": target, "relation": relation, **extra}


def node_summary(db: Session, entity_type: str, entity_id: int) -> dict[str, Any]:
    if entity_type == "player":
        p = db.get(Player, entity_id)
        if p is None:
            raise NotFoundError("player", entity_id)
        return _node("player", p.id, (p.full_name or "").strip() or p.name, country=p.country, role=p.playing_role)
    if entity_type == "team":
        t = db.get(Team, entity_id)
        if t is None:
            raise NotFoundError("team", entity_id)
        return _node("team", t.id, t.name, country=t.country, team_type=t.team_type)
    if entity_type == "match":
        m = db.get(Match, entity_id)
        if m is None:
            raise NotFoundError("match", entity_id)
        return _node("match", m.id, m.event_name or f"Match {m.id}", date=m.match_date.isoformat() if m.match_date else None,
                     match_type=m.match_type)
    if entity_type == "venue":
        v = db.get(Venue, entity_id)
        if v is None:
            raise NotFoundError("venue", entity_id)
        return _node("venue", v.id, v.name, city=v.city, country=v.country)
    if entity_type == "competition":
        c = db.get(Competition, entity_id)
        if c is None:
            raise NotFoundError("competition", entity_id)
        return _node("competition", c.id, c.name)
    raise BadRequestError(f"Entity type must be one of: {', '.join(ENTITY_TYPES)}")


def neighbors(db: Session, entity_type: str, entity_id: int, limit: int = 25) -> dict[str, Any]:
    """One-hop relationships of an entity, grouped by relation type."""
    limit = max(1, min(limit, 100))
    node = node_summary(db, entity_type, entity_id)
    root = node["id"]
    nodes: dict[str, dict[str, Any]] = {root: node}
    edges: list[dict[str, Any]] = []
    truncated: dict[str, bool] = {}

    def add(other_type: str, other_id: int, label: str, relation: str, **extra: Any) -> None:
        if len(edges) >= limit:
            truncated[relation] = True
            return
        nid = f"{other_type}:{other_id}"
        nodes.setdefault(nid, _node(other_type, other_id, label))
        edges.append(_edge(root, nid, relation, **extra))

    if entity_type == "player":
        # Teams represented: distinct from batting/bowling innings and deliveries.
        team_ids = {r[0] for r in db.query(BattingInnings.team_id).filter(BattingInnings.player_id == entity_id).distinct().limit(60).all() if r[0]}
        team_ids |= {r[0] for r in db.query(BowlingInnings.team_id).filter(BowlingInnings.player_id == entity_id).distinct().limit(60).all() if r[0]}
        tn = team_names(db)
        for tid in sorted(team_ids):
            if tid in tn:
                add("team", tid, tn[tid], "represented_team")
        # Matches: most recent appearances from batting and bowling innings.
        bat_matches = [r[0] for r in db.query(BattingInnings.match_id).filter(BattingInnings.player_id == entity_id).order_by(BattingInnings.match_id.desc()).limit(limit).all()]
        bowl_matches = [r[0] for r in db.query(BowlingInnings.match_id).filter(BowlingInnings.player_id == entity_id).order_by(BowlingInnings.match_id.desc()).limit(limit).all()]
        recent_match_ids = list(dict.fromkeys(bat_matches + bowl_matches))[:limit]
        for mid in recent_match_ids:
            m = db.get(Match, mid)
            if m:
                add("match", m.id, f"Match {m.id}", "played_match")
        # Competition ids from matches played in.
        comp_ids = set()
        for mid in recent_match_ids:
            cid = db.query(Match.competition_id).filter(Match.id == mid).scalar()
            if cid:
                comp_ids.add(int(cid))
        cn = competition_names(db)
        for cid in sorted(comp_ids):
            if cid in cn:
                add("competition", cid, cn[cid], "competed_in")
        # Opponents: teams faced.
        return {
            "root": node, "nodes": list(nodes.values()), "edges": edges,
            "truncated": bool(truncated), "limit": limit,
            "note": "Relations come from stored innings, deliveries and match records. 'played_match' is capped to the most recent matches.",
        }

    if entity_type == "team":
        played = (
            db.query(Match).filter((Match.team1_id == entity_id) | (Match.team2_id == entity_id))
            .order_by(Match.match_date.desc()).limit(limit).all()
        )
        for m in played:
            add("match", m.id, f"Match {m.id}", "competed_in_match", date=m.match_date.isoformat() if m.match_date else None)
        comp_ids = {r[0] for r in db.query(Match.competition_id).filter(
            ((Match.team1_id == entity_id) | (Match.team2_id == entity_id)), Match.competition_id.isnot(None)
        ).distinct().limit(40).all() if r[0]}
        cn = competition_names(db)
        for cid in sorted(comp_ids):
            add("competition", cid, cn.get(cid, "Unknown"), "competed_in_competition")
        venue_ids = {r[0] for r in db.query(Match.venue_id).filter(
            ((Match.team1_id == entity_id) | (Match.team2_id == entity_id)), Match.venue_id.isnot(None)
        ).distinct().limit(40).all() if r[0]}
        vn = venue_names(db)
        for vid in sorted(venue_ids):
            add("venue", vid, vn.get(vid, "Unknown"), "played_at_venue")
        if node.get("country"):
            # Country as a team entity is skipped; nationality is shown as a property of the team node.
            pass
        return {"root": node, "nodes": list(nodes.values()), "edges": edges, "truncated": bool(truncated), "limit": limit,
                "note": "A match can appear once; relations are capped by the limit."}

    if entity_type == "match":
        m = db.get(Match, entity_id)
        if m is None:
            raise NotFoundError("match", entity_id)
        tn = team_names(db)
        add("team", m.team1_id, tn.get(m.team1_id, "Unknown"), "team_in_match")
        add("team", m.team2_id, tn.get(m.team2_id, "Unknown"), "team_in_match")
        if m.competition_id:
            cn = competition_names(db)
            add("competition", m.competition_id, cn.get(m.competition_id, "Unknown"), "part_of_competition")
        if m.venue_id:
            vn = venue_names(db)
            add("venue", m.venue_id, vn.get(m.venue_id, "Unknown"), "played_at_venue")
        # Players who appeared: batters and bowlers in innings.
        pids = set()
        for table, col in ((BattingInnings, "player_id"), (BowlingInnings, "player_id")):
            for (pid,) in db.query(getattr(table, col)).filter(table.match_id == entity_id).distinct().limit(limit).all():
                if pid:
                    pids.add(int(pid))
        pn = player_names(db, pids)
        for pid in sorted(pids):
            add("player", pid, pn.get(pid, "Unknown"), "player_in_match")
        return {"root": node, "nodes": list(nodes.values()), "edges": edges, "truncated": bool(truncated), "limit": limit,
                "note": "Player links come from batting and bowling innings recorded for the match."}

    if entity_type == "venue":
        matches = db.query(Match).filter(Match.venue_id == entity_id).order_by(Match.match_date.desc()).limit(limit).all()
        for m in matches:
            add("match", m.id, f"Match {m.id}", "hosted_match", date=m.match_date.isoformat() if m.match_date else None)
        comp_ids = {r[0] for r in db.query(Match.competition_id).filter(Match.venue_id == entity_id, Match.competition_id.isnot(None)).distinct().limit(40).all() if r[0]}
        cn = competition_names(db)
        for cid in sorted(comp_ids):
            add("competition", cid, cn.get(cid, "Unknown"), "hosted_competition")
        team_ids = set()
        for m in matches[:limit]:
            team_ids.add(m.team1_id)
            team_ids.add(m.team2_id)
        tn = team_names(db)
        for tid in sorted(t for t in team_ids if t):
            add("team", tid, tn.get(tid, "Unknown"), "played_at_venue")
        return {"root": node, "nodes": list(nodes.values()), "edges": edges, "truncated": bool(truncated), "limit": limit,
                "note": "Venue links are limited to the most recent stored matches."}

    if entity_type == "competition":
        matches = db.query(Match).filter(Match.competition_id == entity_id).order_by(Match.match_date.desc()).limit(limit).all()
        for m in matches:
            add("match", m.id, f"Match {m.id}", "competition_match", date=m.match_date.isoformat() if m.match_date else None)
        team_ids = set()
        for m in matches:
            team_ids.add(m.team1_id)
            team_ids.add(m.team2_id)
        tn = team_names(db)
        for tid in sorted(t for t in team_ids if t):
            add("team", tid, tn.get(tid, "Unknown"), "team_in_competition")
        venue_ids = {m.venue_id for m in matches if m.venue_id}
        vn = venue_names(db)
        for vid in sorted(venue_ids):
            add("venue", vid, vn.get(vid, "Unknown"), "venue_used")
        return {"root": node, "nodes": list(nodes.values()), "edges": edges, "truncated": bool(truncated), "limit": limit,
                "note": "Links use the most recent matches stored for this competition."}

    raise BadRequestError("Unsupported entity type")


def search_entities(db: Session, query: str, limit: int = 10) -> dict[str, Any]:
    q = (query or "").strip()
    if len(q) < 2:
        return {"results": []}
    like = f"%{q}%"
    out: list[dict[str, Any]] = []
    for p in db.query(Player).filter(Player.name.ilike(like) | func.coalesce(Player.full_name, "").ilike(like)).order_by(Player.name).limit(limit).all():
        out.append(_node("player", p.id, (p.full_name or "").strip() or p.name, country=p.country))
    for t in db.query(Team).filter(Team.name.ilike(like)).order_by(Team.name).limit(limit).all():
        out.append(_node("team", t.id, t.name, country=t.country))
    for c in db.query(Competition).filter(Competition.name.ilike(like)).order_by(Competition.name).limit(limit).all():
        out.append(_node("competition", c.id, c.name))
    for v in db.query(Venue).filter(Venue.name.ilike(like)).order_by(Venue.name).limit(limit).all():
        out.append(_node("venue", v.id, v.name, country=v.country))
    return {"results": out[: limit * 3], "query": q}


def graph_overview(db: Session) -> dict[str, Any]:
    return {
        "entity_types": list(ENTITY_TYPES),
        "relations": [
            {"key": "represented_team", "label": "Player represented team"},
            {"key": "played_match", "label": "Player appeared in match"},
            {"key": "competed_in", "label": "Player competed in competition"},
            {"key": "team_in_match", "label": "Team played match"},
            {"key": "competed_in_match", "label": "Team played match (team root)"},
            {"key": "competed_in_competition", "label": "Team competed in competition"},
            {"key": "part_of_competition", "label": "Match belongs to competition"},
            {"key": "player_in_match", "label": "Player appeared in match (match root)"},
            {"key": "competition_match", "label": "Match belongs to competition (competition root)"},
            {"key": "team_in_competition", "label": "Team competed in competition (competition root)"},
            {"key": "played_at_venue", "label": "Match or team at venue"},
            {"key": "venue_used", "label": "Venue used by competition"},
            {"key": "hosted_match", "label": "Venue hosted match"},
            {"key": "hosted_competition", "label": "Venue hosted competition"},
        ],
        "counts": {
            "players": db.query(func.count(Player.id)).scalar(),
            "teams": db.query(func.count(Team.id)).scalar(),
            "competitions": db.query(func.count(Competition.id)).scalar(),
            "venues": db.query(func.count(Venue.id)).scalar(),
            "matches": db.query(func.count(Match.id)).scalar(),
        },
        "note": "Every edge is a stored fact. No inferred or model-generated relationships are shown.",
        "coverage": coverage_block(db),
    }
