"""Parser for Cricsheet JSON match files (format version 1.3.0).

Turns a raw Cricsheet match document into a normalized dictionary. It does not
touch the database; validation and ingestion run afterwards.
"""
from __future__ import annotations

from datetime import date
from typing import Any


class ParseError(ValueError):
    pass


def _extras(raw: dict[str, Any] | None) -> dict[str, int]:
    raw = raw or {}
    return {
        "wides": int(raw.get("wides", 0) or 0),
        "noballs": int(raw.get("noballs", 0) or 0),
        "byes": int(raw.get("byes", 0) or 0),
        "legbyes": int(raw.get("legbyes", 0) or 0),
        "penalty": int(raw.get("penalty", 0) or 0),
    }


def parse_match(raw: dict[str, Any], source_match_id: str) -> dict[str, Any]:
    info = raw.get("info") or {}
    if not info.get("teams") or len(info["teams"]) != 2:
        raise ParseError("info.teams must contain exactly two teams")
    if not info.get("dates"):
        raise ParseError("info.dates is required")

    people: dict[str, str] = dict((info.get("registry") or {}).get("people") or {})
    venue_ids: dict[str, str] = dict((info.get("registry") or {}).get("venues") or {})
    teams = list(info["teams"])
    event = info.get("event") or {}
    outcome = dict(info.get("outcome") or {})
    toss = info.get("toss") or {}
    players = {team: list(names or []) for team, names in (info.get("players") or {}).items()}

    match_date = date.fromisoformat(str(info["dates"][0])[:10])
    event_match_number = event.get("match_number")
    try:
        event_match_number = int(event_match_number) if event_match_number is not None else None
    except (TypeError, ValueError):
        event_match_number = None

    warnings: list[str] = []
    innings_out: list[dict[str, Any]] = []
    super_over_seen = False
    for idx, inn in enumerate(raw.get("innings") or [], start=1):
        batting_team = inn.get("team")
        if batting_team not in teams:
            raise ParseError(f"innings team {batting_team!r} is not in info.teams")
        bowling_team = teams[1] if batting_team == teams[0] else teams[0]
        is_super_over = bool(inn.get("super_over")) or bool(super_over_seen)
        if is_super_over:
            super_over_seen = True
        penalty = inn.get("penalty_runs") or {}
        deliveries_out: list[dict[str, Any]] = []
        overs = inn.get("overs") or []
        for over_obj in overs:
            over_number = int(over_obj.get("over", 0))
            for seq, d in enumerate(over_obj.get("deliveries") or [], start=1):
                runs = d.get("runs") or {}
                ex_raw = d.get("extras") or {}
                wickets_raw = d.get("wickets") or []
                batter = d.get("batter")
                bowler = d.get("bowler")
                non_striker = d.get("non_striker")
                if not batter or not bowler or not non_striker:
                    raise ParseError(f"delivery missing batter/bowler/non_striker in over {over_number}")
                if not people.get(batter) or not people.get(bowler):
                    warnings.append(f"delivery references unregistered player: {batter} / {bowler}")
                actual = d.get("actual_delivery")
                try:
                    actual_int = int(round(float(actual))) if actual is not None else None
                except (TypeError, ValueError):
                    actual_int = None
                deliveries_out.append({
                    "over_number": over_number,
                    "ball_in_over": seq,
                    "actual_delivery": actual_int,
                    "batter": batter,
                    "non_striker": non_striker,
                    "bowler": bowler,
                    "batter_runs": int(runs.get("batter", 0) or 0),
                    "extra_runs": int(runs.get("extras", 0) or 0),
                    "total_runs": int(runs.get("total", 0) or 0),
                    "extras": _extras(ex_raw),
                    "wickets": [
                        {
                            "player_out": w.get("player_out") or batter,
                            "kind": w.get("kind") or "unknown",
                            "fielder_names": [f.get("name") for f in (w.get("fielders") or []) if f.get("name")],
                            "fielder_ids": [f.get("id") for f in (w.get("fielders") or []) if f.get("id")],
                        }
                        for w in wickets_raw
                    ],
                })
        target = inn.get("target")
        if isinstance(target, dict):
            target = target.get("runs")
        innings_out.append({
            "innings_number": idx,
            "batting_team": batting_team,
            "bowling_team": bowling_team,
            "is_super_over": is_super_over,
            "declared": bool(inn.get("declared")),
            "forfeited": bool(inn.get("forfeited")),
            "penalty_runs_pre": int((penalty.get("pre") or 0) if isinstance(penalty, dict) else 0),
            "penalty_runs_post": int((penalty.get("post") or 0) if isinstance(penalty, dict) else 0),
            "target": int(target) if target is not None else None,
            "deliveries": deliveries_out,
        })

    return {
        "source_match_id": str(source_match_id),
        "match_type": str(info.get("match_type") or "UNKNOWN"),
        "match_type_number": int(info["match_type_number"]) if info.get("match_type_number") is not None else None,
        "gender": str(info.get("gender") or "unknown"),
        "team_type": str(info.get("team_type") or "international"),
        "season": str(info.get("season") or match_date.year),
        "event_name": (event.get("name") or "").strip(),
        "event_match_number": event_match_number,
        "event_stage": event.get("stage") or "",
        "venue_raw": info.get("venue") or "",
        "venue_registry_id": (venue_ids.get(info.get("venue") or "") if info.get("venue") else None),
        "city": info.get("city") or "",
        "match_date": match_date,
        "dates": [str(d)[:10] for d in info.get("dates") or []],
        "overs_limit": int(info["overs"]) if info.get("overs") is not None else None,
        "balls_per_over": int(info.get("balls_per_over") or 6),
        "teams": teams,
        "toss": {
            "winner": toss.get("winner"),
            "decision": toss.get("decision") or "",
            "uncontested": bool(toss.get("uncontested")),
        },
        "outcome": outcome,
        "player_of_match": list(info.get("player_of_match") or []),
        "officials": info.get("officials") or {},
        "players": players,
        "people": people,
        "innings": innings_out,
        "warnings": warnings,
    }
