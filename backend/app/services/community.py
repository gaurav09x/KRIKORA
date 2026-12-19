"""Community scoring: user-created matches with ball-by-ball entry, corrections
with an audit trail, and clear separation from official data."""
from __future__ import annotations

import hashlib
import secrets
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models import AuditLog, CommunityMatch, CommunityScoreEvent
from app.statistics.engine import analyze_innings, balls_to_overs, format_result_text

MAX_EVENTS_PER_MATCH = 1200
MIN_EVENT_INTERVAL_SECONDS = 0.0  # per-scorer rate limiting handled by API middleware
EXTRA_TYPES = {"", "wide", "noball", "bye", "legbye"}
WICKET_KINDS = {"", "bowled", "caught", "caught and bowled", "lbw", "stumped", "run out", "hit wicket", "retired hurt", "obstructing the field"}


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _check_scorer(match: CommunityMatch, scorer_key: str) -> None:
    if not scorer_key or _hash_key(scorer_key) != match.scorer_key_hash:
        raise ForbiddenError("A valid scorer key is required for this community match")


def create_match(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    title = (payload.get("title") or "").strip()
    team1 = (payload.get("team1_name") or "").strip()
    team2 = (payload.get("team2_name") or "").strip()
    scorer = (payload.get("scorer_name") or "").strip()
    if not title or not team1 or not team2 or not scorer:
        raise BadRequestError("title, team1_name, team2_name and scorer_name are required")
    if team1.lower() == team2.lower():
        raise BadRequestError("team1_name and team2_name must differ")
    overs = int(payload.get("overs_limit") or 20)
    if overs < 1 or overs > 50:
        raise BadRequestError("overs_limit must be between 1 and 50")
    team1_players = [str(p).strip() for p in (payload.get("team1_players") or []) if str(p).strip()][:11]
    team2_players = [str(p).strip() for p in (payload.get("team2_players") or []) if str(p).strip()][:11]
    scorer_key = secrets.token_urlsafe(24)
    m = CommunityMatch(
        title=title[:200], venue_text=(payload.get("venue_text") or "")[:200], team1_name=team1[:120],
        team2_name=team2[:120], team1_players=team1_players, team2_players=team2_players,
        overs_limit=overs, scorer_name=scorer[:120], scorer_key_hash=_hash_key(scorer_key),
        record_type="COMMUNITY_UNVERIFIED", status="IN_PROGRESS", published=False,
    )
    db.add(m)
    db.flush()
    db.add(AuditLog(entity_type="community_match", entity_id=str(m.id), action="created", actor=scorer,
                    after={"title": m.title, "teams": [team1, team2]}, reason="Community match created"))
    db.commit()
    return {"match": serialize_community_match(m), "scorer_key": scorer_key,
            "scorer_key_note": "Store this key securely. It is shown once and is needed to score and correct this match."}


def serialize_community_match(m: CommunityMatch) -> dict[str, Any]:
    return {
        "id": m.id, "title": m.title, "venue": m.venue_text, "team1_name": m.team1_name, "team2_name": m.team2_name,
        "team1_players": m.team1_players or [], "team2_players": m.team2_players or [],
        "overs_limit": m.overs_limit, "balls_per_over": m.balls_per_over, "scorer_name": m.scorer_name,
        "record_type": m.record_type, "status": m.status, "published": m.published,
        "result_text": m.result_text, "created_at": m.created_at.isoformat() if m.created_at else None,
        "updated_at": m.updated_at.isoformat() if m.updated_at else None,
        "notice": "Community-scored record. Unverified. Never mixed with official match data.",
    }


def _get_match(db: Session, match_id: int) -> CommunityMatch:
    m = db.get(CommunityMatch, match_id)
    if m is None:
        raise NotFoundError("community match", match_id)
    return m


def _active_events(db: Session, match_id: int, innings_number: int | None = None) -> list[CommunityScoreEvent]:
    q = db.query(CommunityScoreEvent).filter(
        CommunityScoreEvent.community_match_id == match_id, CommunityScoreEvent.voided.is_(False))
    if innings_number is not None:
        q = q.filter(CommunityScoreEvent.innings_number == innings_number)
    return q.order_by(CommunityScoreEvent.innings_number, CommunityScoreEvent.id).all()


def _next_position(events: list[CommunityScoreEvent], balls_per_over: int) -> tuple[int, int, int]:
    """Return (over_number, ball_in_over, legal_balls_so_far)."""
    legal_balls = 0
    deliveries_in_over = 0
    for e in events:
        legal = e.extra_type not in ("wide", "noball")
        if legal:
            legal_balls += 1
            if legal_balls % balls_per_over == 0:
                deliveries_in_over = 0
            else:
                deliveries_in_over += 1
        else:
            deliveries_in_over += 1
    return legal_balls // balls_per_over, deliveries_in_over + 1, legal_balls


def _event_to_delivery(e: CommunityScoreEvent) -> dict[str, Any]:
    extras = {"wides": 0, "noballs": 0, "byes": 0, "legbyes": 0, "penalty": 0}
    extra_runs = 0
    if e.extra_type == "wide":
        extras["wides"] = e.extra_runs
        extra_runs = e.extra_runs
    elif e.extra_type == "noball":
        extras["noballs"] = e.extra_runs
        extra_runs = e.extra_runs
    elif e.extra_type == "bye":
        extras["byes"] = e.extra_runs
        extra_runs = e.extra_runs
    elif e.extra_type == "legbye":
        extras["legbyes"] = e.extra_runs
        extra_runs = e.extra_runs
    elif e.extra_runs:
        extras["penalty"] = e.extra_runs
        extra_runs = e.extra_runs
    wickets = []
    if e.wicket_kind:
        wickets.append({"player_out": e.player_out or e.batter_name, "kind": e.wicket_kind, "fielder_names": []})
    return {
        "over_number": e.over_number, "ball_in_over": e.ball_in_over, "batter": e.batter_name,
        "non_striker": e.non_striker_name or "Non-striker", "bowler": e.bowler_name,
        "batter_runs": e.batter_runs, "extra_runs": extra_runs,
        "total_runs": e.batter_runs + extra_runs, "extras": extras, "wickets": wickets,
    }


def _validate_event_payload(payload: dict[str, Any], match: CommunityMatch) -> dict[str, Any]:
    batter = (payload.get("batter_name") or "").strip()
    bowler = (payload.get("bowler_name") or "").strip()
    non_striker = (payload.get("non_striker_name") or "").strip()
    if not batter or not bowler:
        raise BadRequestError("batter_name and bowler_name are required")
    innings = int(payload.get("innings_number") or 1)
    if innings not in (1, 2):
        raise BadRequestError("innings_number must be 1 or 2")
    batter_runs = int(payload.get("batter_runs") or 0)
    extra_runs = int(payload.get("extra_runs") or 0)
    extra_type = (payload.get("extra_type") or "").strip().lower()
    wicket_kind = (payload.get("wicket_kind") or "").strip().lower()
    if batter_runs < 0 or batter_runs > 6:
        raise BadRequestError("batter_runs must be between 0 and 6")
    if extra_type not in EXTRA_TYPES:
        raise BadRequestError(f"extra_type must be one of {sorted(EXTRA_TYPES)}")
    if extra_runs < 0 or extra_runs > 10:
        raise BadRequestError("extra_runs must be between 0 and 10")
    if extra_type in ("wide", "noball", "bye", "legbye") and extra_runs < 1:
        raise BadRequestError("extra_runs must be at least 1 for the chosen extra_type")
    if extra_type == "" and extra_runs > 0:
        raise BadRequestError("extra_runs requires an extra_type")
    if wicket_kind not in WICKET_KINDS:
        raise BadRequestError(f"wicket_kind must be one of {sorted(k for k in WICKET_KINDS if k)}")
    if wicket_kind and extra_type == "wide" and wicket_kind not in ("run out", "stumped", "hit wicket", "obstructing the field"):
        raise BadRequestError(f"{wicket_kind} is not possible on a wide")
    # squad check when squads were supplied
    squad = (match.team1_players or []) + (match.team2_players or [])
    if squad:
        squad_lower = {s.lower() for s in squad}
        for label, name in (("batter_name", batter), ("bowler_name", bowler)):
            if name.lower() not in squad_lower:
                raise BadRequestError(f"{label} {name!r} is not in either squad for this match")
    player_out = (payload.get("player_out") or "").strip()
    if wicket_kind and not player_out:
        player_out = batter
    return {
        "innings_number": innings, "batter_name": batter[:120], "bowler_name": bowler[:120],
        "non_striker_name": non_striker[:120], "batter_runs": batter_runs, "extra_runs": extra_runs,
        "extra_type": extra_type, "wicket_kind": wicket_kind, "player_out": player_out[:120],
    }


def add_event(db: Session, match_id: int, scorer_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    m = _get_match(db, match_id)
    _check_scorer(m, scorer_key)
    if m.status == "COMPLETED":
        raise ConflictError("This match is completed. Correct an existing event instead of adding new ones.")
    client_event_id = str(payload.get("client_event_id") or "").strip()
    if not client_event_id or len(client_event_id) > 64:
        raise BadRequestError("client_event_id is required (max 64 chars) for idempotent scoring")
    existing = db.query(CommunityScoreEvent).filter(
        CommunityScoreEvent.community_match_id == match_id,
        CommunityScoreEvent.client_event_id == client_event_id).first()
    if existing is not None:
        return {"event": _serialize_event(existing), "idempotent_replay": True, "scorecard": scorecard(db, match_id)}
    active = _active_events(db, match_id)
    if len(active) >= MAX_EVENTS_PER_MATCH:
        raise ConflictError("Event limit reached for this community match")
    data = _validate_event_payload(payload, m)
    innings_events = [e for e in active if e.innings_number == data["innings_number"]]
    if data["innings_number"] == 2 and len(active) == len(innings_events):
        raise BadRequestError("Add at least one delivery in innings 1 before starting innings 2")
    over, ball, legal = _next_position(innings_events, m.balls_per_over)
    if legal >= m.overs_limit * m.balls_per_over:
        raise ConflictError(f"Innings {data['innings_number']} is complete ({m.overs_limit} overs bowled).")
    ev = CommunityScoreEvent(
        community_match_id=match_id, client_event_id=client_event_id, over_number=over, ball_in_over=ball,
        created_by=m.scorer_name, revision=1, **data,
    )
    db.add(ev)
    db.flush()
    db.add(AuditLog(entity_type="community_event", entity_id=str(ev.id), action="added", actor=m.scorer_name,
                    after=_serialize_event(ev), reason="Delivery entered"))
    db.commit()
    return {"event": _serialize_event(ev), "idempotent_replay": False, "scorecard": scorecard(db, match_id)}


def _serialize_event(e: CommunityScoreEvent) -> dict[str, Any]:
    return {
        "id": e.id, "client_event_id": e.client_event_id, "innings_number": e.innings_number,
        "over": e.over_number, "ball": e.ball_in_over, "over_display": f"{e.over_number}.{e.ball_in_over}",
        "batter": e.batter_name, "bowler": e.bowler_name, "non_striker": e.non_striker_name,
        "batter_runs": e.batter_runs, "extra_runs": e.extra_runs, "extra_type": e.extra_type,
        "wicket_kind": e.wicket_kind, "player_out": e.player_out, "voided": e.voided, "revision": e.revision,
        "created_by": e.created_by, "created_at": e.created_at.isoformat() if e.created_at else None,
    }


def correct_event(db: Session, match_id: int, event_id: int, scorer_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Corrections never overwrite history: the old event is voided and a revised event is recorded."""
    m = _get_match(db, match_id)
    _check_scorer(m, scorer_key)
    old = db.get(CommunityScoreEvent, event_id)
    if old is None or old.community_match_id != match_id:
        raise NotFoundError("community event", event_id)
    if old.voided:
        raise ConflictError("This event was already corrected or voided; correct the latest revision instead")
    reason = (payload.get("reason") or "").strip()
    if not reason:
        raise BadRequestError("reason is required for a correction")
    merged = {
        "innings_number": old.innings_number, "batter_name": old.batter_name, "bowler_name": old.bowler_name,
        "non_striker_name": old.non_striker_name, "batter_runs": old.batter_runs, "extra_runs": old.extra_runs,
        "extra_type": old.extra_type, "wicket_kind": old.wicket_kind, "player_out": old.player_out,
    }
    for field in ("innings_number", "batter_name", "bowler_name", "non_striker_name", "batter_runs",
                  "extra_runs", "extra_type", "wicket_kind", "player_out"):
        if field in payload and payload[field] is not None:
            merged[field] = payload[field]
    data = _validate_event_payload(merged, m)
    old.voided = True
    old.revision += 1
    correction_count = db.query(func.count(CommunityScoreEvent.id)).filter(
        CommunityScoreEvent.community_match_id == match_id, CommunityScoreEvent.client_event_id.like(f"{old.client_event_id}:c%")).scalar() or 0
    new_event = CommunityScoreEvent(
        community_match_id=match_id, client_event_id=f"{old.client_event_id}:c{correction_count + 1}"[:64],
        over_number=old.over_number, ball_in_over=old.ball_in_over, created_by=m.scorer_name,
        revision=old.revision, **data,
    )
    db.add(new_event)
    db.flush()
    db.add(AuditLog(entity_type="community_event", entity_id=str(new_event.id), action="corrected", actor=m.scorer_name,
                    before=_serialize_event(old), after=_serialize_event(new_event), reason=reason[:300]))
    db.commit()
    return {"corrected_event": _serialize_event(old), "new_event": _serialize_event(new_event), "scorecard": scorecard(db, match_id)}


def publish_match(db: Session, match_id: int, scorer_key: str) -> dict[str, Any]:
    m = _get_match(db, match_id)
    _check_scorer(m, scorer_key)
    m.published = True
    db.add(AuditLog(entity_type="community_match", entity_id=str(m.id), action="published", actor=m.scorer_name,
                    after={"published": True}, reason="Scorer published the match"))
    db.commit()
    return {"match": serialize_community_match(m), "scorecard": scorecard(db, match_id)}


def complete_match(db: Session, match_id: int, scorer_key: str, winner: str | None = None, result_text: str | None = None) -> dict[str, Any]:
    m = _get_match(db, match_id)
    _check_scorer(m, scorer_key)
    card = scorecard(db, match_id)
    if winner and winner not in (m.team1_name, m.team2_name):
        raise BadRequestError("winner must be one of the two teams")
    text = result_text
    if not text:
        totals = card.get("innings_totals", [])
        if winner:
            text = f"{winner} won (community-scored)"
        elif card.get("status") == "IN_PROGRESS" and len(totals) >= 2 and totals[0]["runs"] == totals[1]["runs"]:
            text = "Match tied (community-scored)"
        else:
            text = "Result not recorded (community-scored)"
    m.result_text = text[:250]
    m.status = "COMPLETED"
    db.add(AuditLog(entity_type="community_match", entity_id=str(m.id), action="completed", actor=m.scorer_name,
                    after={"winner": winner, "result_text": m.result_text}, reason="Match completed by scorer"))
    db.commit()
    return {"match": serialize_community_match(m), "scorecard": card}


def scorecard(db: Session, match_id: int) -> dict[str, Any]:
    m = _get_match(db, match_id)
    active = _active_events(db, match_id)
    innings_out: list[dict[str, Any]] = []
    totals: list[dict[str, Any]] = []
    for inn_no, team_name in ((1, m.team1_name), (2, m.team2_name)):
        events = [e for e in active if e.innings_number == inn_no]
        deliveries = [_event_to_delivery(e) for e in events]
        if not deliveries:
            continue
        card = analyze_innings(deliveries, m.balls_per_over)
        innings_out.append({
            "innings_number": inn_no, "batting_team": team_name, **card,
        })
        totals.append({"innings_number": inn_no, "team": team_name, "runs": card["total_runs"],
                       "wickets": card["total_wickets"], "overs": card["overs"]})
    status = "COMPLETED" if m.status == "COMPLETED" else ("IN_PROGRESS" if active else "NOT_STARTED")
    return {
        "match": serialize_community_match(m),
        "status": status,
        "innings": innings_out,
        "innings_totals": totals,
        "events_count": len(active),
        "recent_balls": [_serialize_event(e) for e in active[-12:]],
        "notice": "Community-scored match: unverified data entered by scorers. It is not official and never mixed with official records.",
    }


def match_audit(db: Session, match_id: int) -> list[dict[str, Any]]:
    m = _get_match(db, match_id)
    event_ids = [str(i) for (i,) in db.query(CommunityScoreEvent.id).filter(CommunityScoreEvent.community_match_id == match_id).all()]
    logs = db.query(AuditLog).filter(
        ((AuditLog.entity_type == "community_match") & (AuditLog.entity_id == str(m.id)))
        | ((AuditLog.entity_type == "community_event") & (AuditLog.entity_id.in_(event_ids)))
    ).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).all() if event_ids else db.query(AuditLog).filter(
        AuditLog.entity_type == "community_match", AuditLog.entity_id == str(m.id)).order_by(AuditLog.created_at.desc()).all()
    return [{
        "id": a.id, "entity_type": a.entity_type, "entity_id": a.entity_id, "action": a.action,
        "actor": a.actor, "before": a.before, "after": a.after, "reason": a.reason,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    } for a in logs]


def list_community_matches(db: Session, published_only: bool = True, page: int = 1, page_size: int = 20) -> dict[str, Any]:
    q = db.query(CommunityMatch)
    if published_only:
        q = q.filter(CommunityMatch.published.is_(True))
    total = q.count()
    rows = q.order_by(CommunityMatch.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [serialize_community_match(m) for m in rows], "page": page, "page_size": page_size, "total": total}


def report_abuse(db: Session, match_id: int, reason: str, reporter: str = "anonymous") -> dict[str, Any]:
    m = _get_match(db, match_id)
    if not reason or len(reason) > 500:
        raise BadRequestError("reason is required (max 500 chars)")
    log = AuditLog(entity_type="community_match", entity_id=str(m.id), action="abuse_report",
                   actor=reporter[:120], after={"reason": reason[:500]}, reason="Abuse report submitted")
    db.add(log)
    db.commit()
    return {"reported": True, "match_id": match_id, "report_id": log.id}


def community_leaderboards(db: Session, limit: int = 20) -> dict[str, Any]:
    """Batting/bowling/team leaderboards from published or completed community matches only.

    Community figures are never mixed with official records and always carry the
    COMMUNITY_UNVERIFIED label.
    """
    limit = max(1, min(limit, 100))
    matches = (
        db.query(CommunityMatch)
        .filter(((CommunityMatch.published.is_(True)) | (CommunityMatch.status == "COMPLETED")))
        .order_by(CommunityMatch.id.desc()).limit(200).all()
    )
    batting: dict[str, dict[str, Any]] = {}
    bowling: dict[str, dict[str, Any]] = {}
    teams: dict[str, dict[str, Any]] = {}
    considered = 0
    for m in matches:
        card = scorecard(db, m.id)
        if not card["innings"]:
            continue
        considered += 1
        for inn in card["innings"]:
            for line in inn.get("batting", []) or []:
                name = line.get("player") or line.get("batter") or line.get("name")
                if not name or not line.get("batted", True):
                    continue
                entry = batting.setdefault(name, {"name": name, "runs": 0, "balls": 0, "innings": 0, "not_outs": 0, "matches": 0})
                runs = int(line.get("runs", 0) or 0)
                balls = int(line.get("balls", 0) or 0)
                entry["runs"] += runs
                entry["balls"] += balls
                entry["innings"] += 1
                entry["matches"] += 1
                if line.get("not_out"):
                    entry["not_outs"] += 1
            for line in inn.get("bowling", []) or []:
                name = line.get("player") or line.get("bowler") or line.get("name")
                if not name:
                    continue
                entry = bowling.setdefault(name, {"name": name, "wickets": 0, "runs": 0, "balls": 0, "matches": 0})
                entry["wickets"] += int(line.get("wickets", 0) or 0)
                entry["runs"] += int(line.get("runs_conceded", 0) or 0)
                entry["balls"] += int(line.get("balls", 0) or 0)
                entry["matches"] += 1
        for t in card["innings_totals"]:
            name = t["team"]
            entry = teams.setdefault(name, {"team": name, "matches": 0, "wins": 0, "runs": 0})
            entry["matches"] += 1
            entry["runs"] += int(t.get("runs", 0) or 0)
            if card["match"].get("winner") == name or (m.result_text or "").lower().find(name.lower()) == 0:
                entry["wins"] += 1
    for b in batting.values():
        b["average"] = round(b["runs"] / max(1, b["innings"] - b["not_outs"]), 2)
        b["strike_rate"] = round(100.0 * b["runs"] / b["balls"], 2) if b["balls"] else None
    for b in bowling.values():
        b["economy"] = round(6.0 * b["runs"] / b["balls"], 2) if b["balls"] else None
    top_bat = sorted(batting.values(), key=lambda x: -x["runs"])[:limit]
    top_bowl = sorted(bowling.values(), key=lambda x: (-x["wickets"], x["runs"]))[:limit]
    top_teams = sorted(teams.values(), key=lambda x: (-x["wins"], -x["matches"]))[:limit]
    return {
        "record_type": "COMMUNITY_UNVERIFIED",
        "notice": (
            "Community-scored matches only. These entries are not official cricket records and are "
            "kept in separate tables from professional match data."
        ),
        "matches_considered": considered,
        "batting": top_bat,
        "bowling": top_bowl,
        "teams": top_teams,
        "minimum_note": "Leaderboards include every community player with at least one innings in the considered matches.",
    }
