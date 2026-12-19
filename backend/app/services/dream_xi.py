"""Dream XI (Cricket Multiverse): build, save, evaluate and compare custom teams.

Saved teams live in their own tables (hypothetical content). Evaluation is
rule-based and transparent: each player's stored career figures are shown,
and balance rules say what is missing. No combined "team rating" is invented.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models import DreamTeam, DreamTeamPlayer, Player
from app.services.insight_core import coverage_block, player_names
from app.services.stats_queries import StatsFilters, batting_totals, bowling_totals

ROLES = ["batter", "wicketkeeper", "all-rounder", "bowler"]
BOWLING_TYPES = ["pace", "spin", "unknown"]
MAX_PLAYERS = 11
MIN_PLAYERS = 2

# Rule-based thresholds for a balanced XI (documented; not a rating).
BALANCE_RULES = {
    "min_batters_or_allrounders": 5,
    "min_bowlers_or_allrounders": 5,
    "min_wickeepers": 1,
    "min_allrounders": 1,
    "spin_required": True,
}


def _serialize(t: DreamTeam, players: list[DreamTeamPlayer]) -> dict[str, Any]:
    return {
        "id": t.id, "name": t.name, "owner_key": t.owner_key, "format": t.format,
        "era_from": t.era_from, "era_to": t.era_to, "country_filter": t.country_filter,
        "is_public": t.is_public, "captain_player_id": t.captain_player_id,
        "vice_captain_player_id": t.vice_captain_player_id,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        "players": [
            {"player_id": p.player_id, "role": p.role, "bowling_type": p.bowling_type, "slot": p.slot}
            for p in players
        ],
    }


def _load(db: Session, team_id: int) -> tuple[DreamTeam, list[DreamTeamPlayer]]:
    t = db.get(DreamTeam, team_id)
    if t is None:
        raise NotFoundError("dream team", team_id)
    players = (
        db.query(DreamTeamPlayer).filter(DreamTeamPlayer.team_id == team_id)
        .order_by(DreamTeamPlayer.slot.asc()).all()
    )
    return t, players


def create_team(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    name = (payload.get("name") or "").strip()
    if not name or len(name) > 80:
        raise BadRequestError("Team name is required (max 80 characters)")
    fmt = payload.get("format")
    if fmt not in (None, "T20", "ODI", "Test"):
        raise BadRequestError("Format must be T20, ODI or Test")
    owner_key = (payload.get("owner_key") or "local").strip()[:80] or "local"
    t = DreamTeam(
        name=name, owner_key=owner_key, format=fmt,
        era_from=payload.get("era_from"), era_to=payload.get("era_to"),
        country_filter=payload.get("country_filter"),
    )
    db.add(t)
    db.flush()
    items = payload.get("players") or []
    _set_players(db, t, items)
    db.commit()
    db.refresh(t)
    return _serialize(t, _load(db, t.id)[1])


def _validate_players(db: Session, items: list[dict[str, Any]]) -> None:
    if len(items) > MAX_PLAYERS:
        raise BadRequestError(f"A dream team can hold at most {MAX_PLAYERS} players")
    ids = [int(i["player_id"]) for i in items if i.get("player_id") is not None]
    if len(ids) != len(set(ids)):
        raise BadRequestError("A player can only be selected once")
    found = {r[0] for r in db.query(Player.id).filter(Player.id.in_(ids)).all()} if ids else set()
    missing = [i for i in ids if i not in found]
    if missing:
        raise BadRequestError(f"Unknown player id(s): {missing}")
    for i in items:
        role = i.get("role") or "batter"
        if role not in ROLES:
            raise BadRequestError(f"Role must be one of: {', '.join(ROLES)}")
        bt = i.get("bowling_type") or "unknown"
        if bt not in BOWLING_TYPES:
            raise BadRequestError(f"Bowling type must be one of: {', '.join(BOWLING_TYPES)}")


def _set_players(db: Session, t: DreamTeam, items: list[dict[str, Any]]) -> None:
    _validate_players(db, items)
    db.query(DreamTeamPlayer).filter(DreamTeamPlayer.team_id == t.id).delete()
    for slot, i in enumerate(items):
        pid = int(i["player_id"])
        bt = i.get("bowling_type") or "unknown"
        role = i.get("role") or "batter"
        db.add(DreamTeamPlayer(
            team_id=t.id, player_id=pid, role=role, bowling_type=_infer_bowling_type(db, pid, bt), slot=slot,
        ))
    db.flush()


def _infer_bowling_type(db: Session, player_id: int, chosen: str) -> str:
    if chosen != "unknown":
        return chosen
    style = db.query(Player.bowling_style).filter(Player.id == player_id).scalar()
    if not style:
        return "unknown"
    s = style.lower()
    if "spin" in s or "break" in s or "googly" in s or "orthodox" in s or "slow" in s:
        return "spin"
    return "pace"


def update_team(db: Session, team_id: int, payload: dict[str, Any], owner_key: str | None = None) -> dict[str, Any]:
    t, players = _load(db, team_id)
    if owner_key is not None and t.owner_key != owner_key:
        raise BadRequestError("Only the team owner can edit this team")
    if "name" in payload:
        name = (payload.get("name") or "").strip()
        if not name:
            raise BadRequestError("Team name cannot be empty")
        t.name = name[:80]
    if "format" in payload:
        if payload["format"] not in (None, "T20", "ODI", "Test"):
            raise BadRequestError("Format must be T20, ODI or Test")
        t.format = payload["format"]
    for field in ("era_from", "era_to", "country_filter", "is_public", "captain_player_id", "vice_captain_player_id"):
        if field in payload:
            setattr(t, field, payload[field])
    if "players" in payload:
        _set_players(db, t, payload["players"] or [])
        if "captain_player_id" not in payload:
            t.captain_player_id = None
            t.vice_captain_player_id = None
    t.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(t)
    return _serialize(t, _load(db, team_id)[1])


def delete_team(db: Session, team_id: int, owner_key: str | None = None) -> dict[str, Any]:
    t, _ = _load(db, team_id)
    if owner_key is not None and t.owner_key != owner_key:
        raise BadRequestError("Only the team owner can delete this team")
    db.query(DreamTeamPlayer).filter(DreamTeamPlayer.team_id == team_id).delete()
    db.delete(t)
    db.commit()
    return {"deleted": True, "id": team_id}


def list_teams(db: Session, owner_key: str | None = None, public_only: bool = False,
               limit: int = 50, offset: int = 0) -> dict[str, Any]:
    q = db.query(DreamTeam)
    if public_only:
        q = q.filter(DreamTeam.is_public.is_(True))
    elif owner_key is not None:
        q = q.filter(DreamTeam.owner_key == owner_key)
    total = q.count()
    rows = q.order_by(DreamTeam.updated_at.desc(), DreamTeam.id.desc()).offset(offset).limit(limit).all()
    out = []
    for t in rows:
        ps = db.query(DreamTeamPlayer).filter(DreamTeamPlayer.team_id == t.id).order_by(DreamTeamPlayer.slot).all()
        d = _serialize(t, ps)
        d["player_count"] = len(ps)
        out.append(d)
    return {"total": total, "limit": limit, "offset": offset, "teams": out, "record_type": "USER_CONTENT"}


def _player_figures(db: Session, player_ids: list[int], fmt: str | None) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for pid in player_ids:
        f = StatsFilters(player_id=pid, format=fmt)
        bat = batting_totals(db, f)
        bowl = bowling_totals(db, f)
        out[pid] = {
            "batting": bat[0] if bat and bat[0]["innings"] > 0 else None,
            "bowling": bowl[0] if bowl and bowl[0]["innings"] > 0 else None,
        }
    return out


def evaluate_team(db: Session, team_id: int) -> dict[str, Any]:
    t, players = _load(db, team_id)
    names = player_names(db, [p.player_id for p in players])
    figures = _player_figures(db, [p.player_id for p in players], t.format)
    roster = []
    for p in players:
        roster.append({
            "player_id": p.player_id, "player_name": names.get(p.player_id, "Unknown"),
            "role": p.role, "bowling_type": p.bowling_type, "slot": p.slot,
            "captain": p.player_id == t.captain_player_id,
            "vice_captain": p.player_id == t.vice_captain_player_id,
            **figures.get(p.player_id, {}),
        })
    roles = [p.role for p in players]
    counts = {r: roles.count(r) for r in ROLES}
    bowling_types = [p.bowling_type for p in players if p.role in ("bowler", "all-rounder")]
    wickets = sum(int((figures.get(p.player_id, {}).get("bowling") or {}).get("wickets") or 0) for p in players)
    runs = sum(int((figures.get(p.player_id, {}).get("batting") or {}).get("runs") or 0) for p in players)

    strengths: list[str] = []
    gaps: list[str] = []
    if len(players) < MAX_PLAYERS:
        gaps.append(f"{MAX_PLAYERS - len(players)} player slot(s) still empty.")
    bat_depth = counts.get("batter", 0) + counts.get("all-rounder", 0) + counts.get("wicketkeeper", 0)
    bowl_depth = counts.get("bowler", 0) + counts.get("all-rounder", 0)
    if bat_depth >= BALANCE_RULES["min_batters_or_allrounders"]:
        strengths.append(f"Batting depth: {bat_depth} batters/keepers/all-rounders.")
    else:
        gaps.append(f"Only {bat_depth} batting options; a balanced XI lists at least {BALANCE_RULES['min_batters_or_allrounders']}.")
    if bowl_depth >= BALANCE_RULES["min_bowlers_or_allrounders"]:
        strengths.append(f"Bowling depth: {bowl_depth} bowling options.")
    else:
        gaps.append(f"Only {bowl_depth} bowling options; a balanced XI lists at least {BALANCE_RULES['min_bowlers_or_allrounders']}.")
    if counts.get("wicketkeeper", 0) >= BALANCE_RULES["min_wickeepers"]:
        strengths.append("Wicketkeeper selected.")
    else:
        gaps.append("No wicketkeeper selected.")
    if counts.get("all-rounder", 0) >= BALANCE_RULES["min_allrounders"]:
        strengths.append("All-rounder included.")
    else:
        gaps.append("No all-rounder selected.")
    if "spin" in bowling_types and "pace" in bowling_types:
        strengths.append("Pace and spin both present.")
    elif "spin" not in bowling_types:
        gaps.append("No spinner selected (bowling types are taken from the player's stored bowling style or your selection).")
    if "pace" not in bowling_types:
        gaps.append("No pace bowler selected (bowling types are taken from the player's stored bowling style or your selection).")

    return {
        "team": _serialize(t, players),
        "record_type": "USER_CONTENT",
        "evaluation": {
            "player_count": len(players),
            "role_breakdown": counts,
            "bowling_types": {"pace": bowling_types.count("pace"), "spin": bowling_types.count("spin"),
                              "unknown": bowling_types.count("unknown")},
            "strengths": strengths, "gaps": gaps,
            "balance_rules": BALANCE_RULES,
            "rules_note": (
                "Balance is a checklist of selection rules, not a score. Role and bowling type come "
                "from the saved selection; bowling type falls back to the player's stored style."
            ),
        },
        "statistical_summary": {
            "career_runs_in_scope": runs, "career_wickets_in_scope": wickets,
            "format": t.format, "note": "Career totals across stored matches in the team format; they do not add up to a team result."
        },
        "roster": roster,
        "coverage": coverage_block(db),
    }


def compare_teams(db: Session, team_a: int, team_b: int) -> dict[str, Any]:
    a = evaluate_team(db, team_a)
    b = evaluate_team(db, team_b)

    def _strip(e: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": e["team"]["id"], "name": e["team"]["name"], "format": e["team"]["format"],
            "roles": e["evaluation"]["role_breakdown"], "bowling_types": e["evaluation"]["bowling_types"],
            "strengths": e["evaluation"]["strengths"], "gaps": e["evaluation"]["gaps"],
            "career_runs": e["statistical_summary"]["career_runs_in_scope"],
            "career_wickets": e["statistical_summary"]["career_wickets_in_scope"],
            "players": [(r["player_id"], r["player_name"], r["role"]) for r in e["roster"]],
        }

    a_players = {p[0] for p in _strip(a)["players"]}
    b_players = {p[0] for p in _strip(b)["players"]}
    return {
        "record_type": "USER_CONTENT",
        "team_a": _strip(a), "team_b": _strip(b),
        "shared_players": sorted(a_players & b_players),
        "note": (
            "Formats and eras are shown so the comparison stays in context. Career totals from "
            "different formats are not directly comparable."
        ),
    }


def publish_team(db: Session, team_id: int, owner_key: str, is_public: bool) -> dict[str, Any]:
    t, players = _load(db, team_id)
    if t.owner_key != owner_key:
        raise BadRequestError("Only the team owner can share this team")
    t.is_public = is_public
    db.commit()
    return {"id": team_id, "is_public": is_public}
