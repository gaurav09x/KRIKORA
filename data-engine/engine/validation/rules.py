"""Cricket data-quality validation for normalized Cricsheet matches.

Hard errors reject the match. Warnings are recorded and the match is kept with
its usable fields intact.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from app.statistics.engine import parse_extras

VALID_WICKET_KINDS = {
    "bowled", "caught", "caught and bowled", "lbw", "stumped", "run out", "retired hurt",
    "retired out", "retired not out", "hit wicket", "obstructing the field",
    "hit the ball twice", "handled the ball", "timed out", "dead ball", "unknown",
}
BOWLER_CREDIT_KINDS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
NON_WICKET_KINDS = {"retired hurt", "retired not out"}


def validate_match(parsed: dict[str, Any]) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = list(parsed.get("warnings") or [])
    teams = parsed["teams"]

    if teams[0] == teams[1]:
        errors.append("both teams have the same name")
    if parsed["match_date"] > date.today():
        warnings.append(f"match_date {parsed['match_date']} is in the future")

    outcome = parsed.get("outcome") or {}
    winner = outcome.get("winner")
    if winner is not None and winner not in teams:
        errors.append(f"outcome winner {winner!r} is not one of the teams")
    if outcome.get("result") in ("tie", "draw", "no result") and winner:
        warnings.append(f"outcome has result={outcome.get('result')} and winner={winner}")

    batting_teams_regular = set()
    for inn in parsed["innings"]:
        if inn["batting_team"] not in teams:
            errors.append(f"innings {inn['innings_number']}: batting team not in match teams")
        if not inn["is_super_over"]:
            batting_teams_regular.add(inn["batting_team"])
        if not inn["deliveries"] and not inn["forfeited"]:
            warnings.append(f"innings {inn['innings_number']}: no ball-by-ball deliveries")

        last_over = -1
        last_ball = -1
        wicket_count = 0
        for d in inn["deliveries"]:
            over, ball = d["over_number"], d["ball_in_over"]
            if over < last_over or (over == last_over and ball <= last_ball):
                errors.append(f"innings {inn['innings_number']}: delivery order broken at over {over} ball {ball}")
                break
            last_over, last_ball = over, ball
            ex = parse_extras(d.get("extras"))
            if d["batter_runs"] + d["extra_runs"] != d["total_runs"]:
                errors.append(f"innings {inn['innings_number']} over {over}.{ball}: runs do not add up")
            if sum(ex.values()) != d["extra_runs"]:
                errors.append(f"innings {inn['innings_number']} over {over}.{ball}: extras breakdown does not match extra_runs")
            if ex["wides"] and ex["noballs"]:
                warnings.append(f"innings {inn['innings_number']} over {over}.{ball}: ball is both wide and no-ball")
            if (ex["wides"] or ex["noballs"]) and (ex["byes"] or ex["legbyes"]):
                warnings.append(f"innings {inn['innings_number']} over {over}.{ball}: byes/leg-byes recorded with wide/no-ball")
            if d["batter_runs"] > 6:
                warnings.append(f"innings {inn['innings_number']} over {over}.{ball}: batter runs > 6")
            for w in d["wickets"]:
                kind = w["kind"]
                if kind not in VALID_WICKET_KINDS:
                    warnings.append(f"unusual dismissal kind {kind!r} at over {over}.{ball}")
                if kind in NON_WICKET_KINDS:
                    continue
                wicket_count += 1
                if kind == "bowled" and (ex["wides"] or ex["noballs"]):
                    warnings.append(f"bowled recorded on a wide/no-ball at over {over}.{ball}")
                if kind in ("caught", "lbw", "hit wicket") and ex["wides"]:
                    warnings.append(f"{kind} recorded on a wide at over {over}.{ball}")
        if not inn["is_super_over"] and wicket_count > 10:
            errors.append(f"innings {inn['innings_number']}: {wicket_count} wickets exceeds 10")

    for team in teams:
        if parsed["innings"] and team not in batting_teams_regular and not any(
            inn["forfeited"] for inn in parsed["innings"]
        ):
            warnings.append(f"team {team!r} has no regular batting innings recorded")

    return {"errors": errors, "warnings": warnings}
