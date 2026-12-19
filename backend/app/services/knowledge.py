"""Cricket Knowledge Universe: curated, accurate cricket education content.

Content is stored as data (JSON files under `app/data/knowledge`) so it can be
reviewed and corrected without code changes. Nothing here is generated at
request time, and each entry states its reference (MCC Laws / ICC conditions).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "knowledge"


@lru_cache(maxsize=8)
def _load(name: str) -> Any:
    path = DATA_DIR / f"{name}.json"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def rules() -> dict[str, Any]:
    data = _load("rules") or {"sections": []}
    return {
        "sections": data.get("sections", []),
        "references": data.get("references", []),
        "note": (
            "Rules summaries are for learning. The MCC Laws of Cricket and the applicable ICC or "
            "board playing conditions are the authoritative texts."
        ),
    }


def rules_section(slug: str) -> dict[str, Any] | None:
    for section in rules()["sections"]:
        if section.get("slug") == slug:
            return section
    return None


def field_positions() -> dict[str, Any]:
    data = _load("field") or {"positions": [], "field_zones": []}
    return {
        "positions": data.get("positions", []),
        "zones": data.get("field_zones", []),
        "coordinate_note": (
            "Coordinates are relative screen positions on a stylised top-down field "
            "(0-100 on each axis, striker at bottom centre). They are a teaching aid, "
            "not survey data or tracking data."
        ),
    }


def bowling_education() -> dict[str, Any]:
    data = _load("bowling") or {"entries": []}
    return {"entries": data.get("entries", []),
            "note": "Explanations describe technique. KRIKORA has no ball-tracking data, so it never claims to measure a real delivery."}


def batting_education() -> dict[str, Any]:
    data = _load("batting") or {"entries": []}
    return {"entries": data.get("entries", [])}


def challenge_bank() -> dict[str, Any]:
    data = _load("challenges") or {"challenges": []}
    return {"challenges": data.get("challenges", [])}


def challenge_by_id(challenge_id: str) -> dict[str, Any] | None:
    for c in challenge_bank()["challenges"]:
        if c.get("id") == challenge_id:
            return c
    return None


def challenges_for_topic(topic: str | None = None) -> dict[str, Any]:
    items = challenge_bank()["challenges"]
    if topic:
        items = [c for c in items if c.get("topic") == topic]
    return {
        "challenges": [{k: v for k, v in c.items() if k != "answer"} for c in items],
        "count": len(items),
        "note": "Answers are checked server-side; the client receives the options only.",
    }


def check_answer(challenge_id: str, answer: str) -> dict[str, Any]:
    c = challenge_by_id(challenge_id)
    if c is None:
        return {"found": False, "correct": False, "explanation": "Unknown challenge id."}
    correct = str(c.get("answer", "")).strip().lower() == str(answer or "").strip().lower()
    return {
        "found": True,
        "challenge_id": challenge_id,
        "correct": correct,
        "correct_answer": c.get("answer"),
        "explanation": c.get("explanation", ""),
        "topic": c.get("topic"),
    }
