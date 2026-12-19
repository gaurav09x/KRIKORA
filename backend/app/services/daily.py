"""Daily Cricket Discovery: briefing, on-this-day, daily challenge, record watch
and the personal cricket universe.

All content is computed from stored records; the 'today' page never invents
fixtures or live scores. Dates are stored UTC and presented by the client.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import BadRequestError, NotFoundError
from app.models import (
    BattingInnings, BowlingInnings, Competition, Delivery, Innings, Match, Player, Team,
    UserChallengeAttempt, UserFavorite, Venue,
)
from app.services import knowledge as knowledge_svc
from app.services import records_advanced as rec
from app.services.insight_core import (
    coverage_block, competition_names, player_names, team_names, venue_names,
)


def _date_or_today(day: date | None) -> date:
    return day or datetime.now(timezone.utc).date()


# ---------------------------------------------------------------- briefing
def daily_briefing(db: Session, day: date | None = None, fmt: str | None = None) -> dict[str, Any]:
    """Verified results on a date, historical notes, and no fabricated fixtures."""
    day = _date_or_today(day)
    q = db.query(Match).filter(Match.match_date == day)
    if fmt:
        q = q.filter(Match.match_type == fmt)
    matches = q.order_by(Match.id).limit(60).all()
    tn = team_names(db)
    results = []
    for m in matches:
        results.append({
            "match_id": m.id, "match_type": m.match_type, "gender": m.gender,
            "team1": tn.get(m.team1_id, "Unknown"), "team2": tn.get(m.team2_id, "Unknown"),
            "winner_team_id": m.winner_team_id,
            "winner": tn.get(m.winner_team_id) if m.winner_team_id else None,
            "outcome_result": m.outcome_result, "outcome_text": m.outcome_text,
            "venue_id": m.venue_id, "event": m.event_name,
        })
    return {
        "record_type": "OFFICIAL",
        "date": day.isoformat(),
        "date_utc_note": "Dates are UTC calendar dates from the stored match records.",
        "format": fmt,
        "results": results,
        "results_count": len(results),
        "historical_notes": _on_this_day_notes(db, day),
        "records_spotlight": _records_spotlight(db),
        "upcoming_matches": _upcoming_status(),
        "coverage": coverage_block(db, sample_size=len(results)),
    }


def _upcoming_status() -> dict[str, Any]:
    return {
        "available": False,
        "status": "BLOCKED_BY_DATA",
        "fixtures": [],
        "reason": (
            "No licensed upcoming-fixtures source is connected. KRIKORA does not fabricate "
            "or scrape fixture lists. Only stored completed matches are shown."
        ),
    }


def _records_spotlight(db: Session) -> dict[str, Any]:
    out: dict[str, Any] = {}
    try:
        watch = rec.record_watch(db, None, limit=5)
        out["record_watch"] = watch.get("watch", [])[:5]
        out["watch_note"] = watch.get("note")
    except Exception:  # pragma: no cover - defensive for sparse datasets
        out["record_watch"] = []
    return out


# ------------------------------------------------------------ on this day
def _on_this_day_notes(db: Session, day: date) -> dict[str, Any]:
    month, dom = day.month, day.day
    matches = (
        db.query(Match)
        .filter(func.extract("month", Match.match_date) == month,
                func.extract("day", Match.match_date) == dom)
        .order_by(Match.match_date.desc()).limit(400).all()
    )
    years: dict[int, int] = {}
    for m in matches:
        if m.match_date:
            years[m.match_date.year] = years.get(m.match_date.year, 0) + 1
    return {
        "date": f"{month:02d}-{dom:02d}",
        "matches_on_record": len(matches),
        "years_with_matches": len(years),
        "earliest_year": min(years) if years else None,
        "latest_year": max(years) if years else None,
        "note": (
            "Counts come from matches stored with this calendar date (any year). "
            "The stored archive is not a complete record of all cricket played on this date."
        ),
    }


# ------------------------------------------------------------ daily mystery
MYSTERY_METHOD = (
    "One deterministic mystery per UTC day: the player or team is chosen by hashing the date "
    "over the ordered candidate list, so the same day always gives the same puzzle on this database."
)


def _pick(items: list[Any], day: date, salt: str = "") -> Any:
    if not items:
        return None
    key = f"{day.isoformat()}:{salt}".encode()
    idx = int.from_bytes(key, "big") % len(items)
    return items[idx]


def _daily_candidates(db: Session) -> list[dict[str, Any]]:
    """Candidates with enough stored data to make a fair clue set."""
    out: list[dict[str, Any]] = []
    # Player mystery: players with 500+ T20 runs and at least 5 innings.
    bat = (
        db.query(BattingInnings.player_id, func.sum(BattingInnings.runs).label("runs"),
                 func.count(func.distinct(BattingInnings.match_id)).label("matches"))
        .join(Match, Match.id == BattingInnings.match_id)
        .filter(Match.match_type == "T20")
        .group_by(BattingInnings.player_id)
        .having(func.sum(BattingInnings.runs) >= 800)
        .having(func.count(func.distinct(BattingInnings.match_id)) >= 15)
        .order_by(BattingInnings.player_id).all()
    )
    names = player_names(db, [r[0] for r in bat])
    countries = dict(db.query(Player.id, Player.country).filter(Player.id.in_(set(names))).all())
    for pid, runs, matches in bat:
        if not names.get(int(pid)):
            continue
        out.append({
            "kind": "player",
            "key": f"player:{int(pid)}",
            "answer": names[int(pid)],
            "clues": [
                f"Format: T20 matches in the stored archive.",
                f"{int(matches)} matches, {int(runs)} runs.",
                f"Country: {countries.get(int(pid)) or 'not recorded'}.",
            ],
        })
    return out


def _player_guess_options(db: Session, answer: str, day: date) -> list[str]:
    # Choose 3 distractor names from the stored player list deterministically.
    rows = (
        db.query(Player.name).filter(Player.name != answer, func.length(Player.name) >= 3)
        .order_by(Player.id).limit(600).all()
    )
    names = [r[0] for r in rows]
    opts = [answer]
    start = int.from_bytes(f"{day.isoformat()}:d".encode(), "big") % max(1, len(names))
    i = 0
    while len(opts) < 4 and names and i < len(names):
        cand = names[(start + i * 37) % len(names)]
        if cand not in opts:
            opts.append(cand)
        i += 1
    return opts


def daily_challenge(db: Session, day: date | None = None, owner_key: str | None = None) -> dict[str, Any]:
    day = _date_or_today(day)
    # A knowledge challenge and a data mystery on alternate days, both deterministic.
    if day.toordinal() % 2 == 0:
        bank = knowledge_svc.challenge_bank()["challenges"]
        ch = _pick(bank, day, "knowledge")
        payload = {
            "kind": "knowledge",
            "id": ch["id"], "topic": ch["topic"], "question": ch["question"],
            "options": ch["options"], "difficulty": ch["difficulty"],
        }
        check = knowledge_svc.check_answer
    else:
        cands = _daily_candidates(db)
        c = _pick(cands, day, "player")
        if c is None:
            # Fall back to a knowledge challenge when stats are too sparse.
            bank = knowledge_svc.challenge_bank()["challenges"]
            ch = _pick(bank, day, "knowledge")
            payload = {"kind": "knowledge", "id": ch["id"], "topic": ch["topic"],
                       "question": ch["question"], "options": ch["options"], "difficulty": ch["difficulty"]}
            check = knowledge_svc.check_answer
        else:
            payload = {
                "kind": "player_mystery", "id": c["key"], "topic": "statistics",
                "question": "Which player fits these stored T20 clues?", "clues": c["clues"],
                "options": _player_guess_options(db, c["answer"], day), "difficulty": "medium",
            }
            check = lambda cid, ans: _check_mystery(c, cid, ans)  # noqa: E731

    attempt = None
    if owner_key:
        row = (
            db.query(UserChallengeAttempt)
            .filter(UserChallengeAttempt.owner_key == owner_key,
                    UserChallengeAttempt.challenge_date == day).order_by(UserChallengeAttempt.id.desc()).first()
        )
        if row:
            attempt = {"correct": row.correct, "answer_given": row.answer_given,
                       "created_at": row.created_at.isoformat() if row.created_at else None}
    payload.update({
        "date": day.isoformat(), "record_type": "OFFICIAL_OR_REFERENCE",
        "method": MYSTERY_METHOD if payload["kind"] == "player_mystery" else "Curated knowledge question from the KRIKORA knowledge bank.",
        "attempt": attempt,
        "coverage": coverage_block(db),
    })
    return payload


def _check_mystery(c: dict[str, Any], cid: str, answer: str) -> dict[str, Any]:
    ok = cid == c["key"] and (answer or "").strip().lower() == c["answer"].strip().lower()
    return {"found": cid == c["key"], "correct": ok, "correct_answer": c["answer"],
            "explanation": "The clues came from the stored T20 batting record for this player."}


def submit_challenge(db: Session, owner_key: str, day: date | None, answer: str) -> dict[str, Any]:
    owner_key = (owner_key or "").strip()[:80]
    if not owner_key:
        raise BadRequestError("owner_key is required")
    day = _date_or_today(day)
    ch = daily_challenge(db, day, owner_key=None)
    if ch["kind"] == "knowledge":
        res = knowledge_svc.check_answer(ch["id"], answer)
    else:
        cands = _daily_candidates(db)
        c = _pick(cands, day, "player")
        res = _check_mystery(c, ch["id"], answer) if c else {"found": False, "correct": False}
    row = UserChallengeAttempt(
        owner_key=owner_key, challenge_date=day, challenge_key=ch["kind"], challenge_id=ch["id"],
        correct=bool(res.get("correct")), answer_given=(answer or "")[:120],
    )
    db.add(row)
    db.commit()
    streak = _streak(db, owner_key, day)
    return {
        "date": day.isoformat(), "correct": bool(res.get("correct")),
        "correct_answer": res.get("correct_answer"), "explanation": res.get("explanation", ""),
        "streak": streak, "attempt_id": row.id,
        "note": "Each submission is stored; the streak counts consecutive days ending today with a correct answer.",
    }


def _streak(db: Session, owner_key: str, day: date) -> int:
    rows = (
        db.query(UserChallengeAttempt.challenge_date, UserChallengeAttempt.correct)
        .filter(UserChallengeAttempt.owner_key == owner_key)
        .order_by(UserChallengeAttempt.id).all()
    )
    by_date: dict[date, bool] = {}
    for d, ok in rows:
        by_date[d] = by_date.get(d, False) or bool(ok)
    streak = 0
    cur = day
    while by_date.get(cur):
        streak += 1
        cur = cur.fromordinal(cur.toordinal() - 1)
    return streak


def challenge_history(db: Session, owner_key: str, limit: int = 30) -> dict[str, Any]:
    rows = (
        db.query(UserChallengeAttempt)
        .filter(UserChallengeAttempt.owner_key == owner_key)
        .order_by(UserChallengeAttempt.created_at.desc(), UserChallengeAttempt.id.desc()).limit(limit).all()
    )
    return {
        "owner_key": owner_key,
        "attempts": [{
            "id": r.id, "date": r.challenge_date.isoformat(), "kind": r.challenge_key,
            "challenge_id": r.challenge_id, "correct": r.correct, "answer_given": r.answer_given,
        } for r in rows],
        "note": "Attempts are stored per owner key. This local build has no account system.",
    }


# ------------------------------------------------------------ personal universe
FAVORITE_TYPES = ("player", "team", "competition", "venue", "match", "dream_team", "investigation", "record")


def list_favorites(db: Session, owner_key: str) -> dict[str, Any]:
    rows = (
        db.query(UserFavorite).filter(UserFavorite.owner_key == owner_key)
        .order_by(UserFavorite.entity_type, UserFavorite.id).all()
    )
    return {
        "owner_key": owner_key,
        "favorites": [{"id": f.id, "entity_type": f.entity_type, "entity_id": f.entity_id,
                       "label": f.label, "created_at": f.created_at.isoformat() if f.created_at else None}
                      for f in rows],
        "feed_note": "Favourites power the personal discovery feed in the Daily screen.",
    }


def add_favorite(db: Session, owner_key: str, entity_type: str, entity_id: str, label: str = "") -> dict[str, Any]:
    entity_type = (entity_type or "").strip()
    if entity_type not in FAVORITE_TYPES:
        raise BadRequestError(f"entity_type must be one of: {', '.join(FAVORITE_TYPES)}")
    entity_id = str(entity_id).strip()
    if not entity_id:
        raise BadRequestError("entity_id is required")
    existing = (
        db.query(UserFavorite).filter(UserFavorite.owner_key == owner_key,
                                      UserFavorite.entity_type == entity_type,
                                      UserFavorite.entity_id == entity_id).first()
    )
    if existing:
        return {"favorite": {"id": existing.id, "entity_type": existing.entity_type,
                             "entity_id": existing.entity_id, "label": existing.label}, "created": False}
    row = UserFavorite(owner_key=owner_key, entity_type=entity_type, entity_id=entity_id, label=(label or "")[:200])
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"favorite": {"id": row.id, "entity_type": row.entity_type, "entity_id": row.entity_id,
                         "label": row.label}, "created": True}


def remove_favorite(db: Session, owner_key: str, favorite_id: int) -> dict[str, Any]:
    row = db.get(UserFavorite, favorite_id)
    if row is None or row.owner_key != owner_key:
        raise NotFoundError("favourite", favorite_id)
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": favorite_id}


def personal_feed(db: Session, owner_key: str) -> dict[str, Any]:
    favs = list_favorites(db, owner_key)["favorites"]
    player_ids = [int(f["entity_id"]) for f in favs if f["entity_type"] == "player" and f["entity_id"].isdigit()]
    team_ids = [int(f["entity_id"]) for f in favs if f["entity_type"] == "team" and f["entity_id"].isdigit()]
    items: list[dict[str, Any]] = []
    if player_ids:
        watch = rec.record_watch(db, None, limit=200)
        for w in watch.get("watch", []):
            if w.get("player_id") in player_ids:
                items.append({"kind": "record_watch", "player_id": w["player_id"],
                              "player_name": w["player_name"], "text": w.get("detail") or "Approaching a milestone",
                              "projected": True})
        names = player_names(db, player_ids)
        for pid in player_ids[:10]:
            items.append({"kind": "favourite_player", "player_id": pid, "player_name": names.get(pid, "Unknown"),
                          "text": "Open the player DNA profile."})
    if team_ids:
        tn = team_names(db)
        for tid in team_ids[:10]:
            items.append({"kind": "favourite_team", "team_id": tid, "team_name": tn.get(tid, "Unknown"),
                          "text": "Recent rivalries and records are available from the team page."})
    return {
        "owner_key": owner_key, "favorites_count": len(favs), "items": items[:40],
        "note": "The feed is computed from your saved favourites and the stored records. It does not invent news.",
    }
