"""Pure cricket statistics rules for KRIKORA.

All functions here are deterministic and work on plain delivery dictionaries,
so the same code is reused by the ingestion validator, the community scorer
and unit tests. Definitions are documented in docs/STATISTICS_METHODOLOGY.md.

Delivery dict keys used:
    over_number, ball_in_over, batter, non_striker, bowler,
    batter_runs, extra_runs, total_runs,
    extras: {wides, noballs, byes, legbyes, penalty},
    wickets: [{player_out, kind}]
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Iterable

# Dismissal kinds for which the bowler is credited with the wicket.
BOWLER_WICKET_KINDS = frozenset({"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"})

# Dismissals that are not counted as a team wicket in the scorecard total.
NON_WICKET_DISMISSALS = frozenset({"retired hurt", "retired not out"})

EXTRA_KEYS = ("wides", "noballs", "byes", "legbyes", "penalty")


# --------------------------------------------------------------------------
# Over / ball arithmetic
# --------------------------------------------------------------------------
def balls_to_overs(balls: int, balls_per_over: int = 6) -> str:
    """Convert a legal-ball count to cricket over notation (e.g. 10 balls -> '1.4')."""
    if balls < 0:
        raise ValueError("balls must be >= 0")
    return f"{balls // balls_per_over}.{balls % balls_per_over}"


def overs_to_balls(overs: float | str, balls_per_over: int = 6) -> int:
    """Convert cricket over notation (e.g. '1.4') to legal balls. Never use float overs in maths."""
    text = str(overs)
    if "." in text:
        whole, frac = text.split(".", 1)
        frac_val = int(frac or 0)
    else:
        whole, frac_val = text, 0
    if frac_val >= balls_per_over:
        raise ValueError(f"invalid over notation: {overs}")
    return int(whole) * balls_per_over + frac_val


def parse_extras(extras: dict[str, Any] | None) -> dict[str, int]:
    extras = extras or {}
    return {k: int(extras.get(k, 0) or 0) for k in EXTRA_KEYS}


def is_legal_delivery(extras: dict[str, Any] | None) -> bool:
    """Wides and no-balls are not legal balls; byes, leg-byes and penalties are."""
    ex = extras or {}
    return not ex.get("wides") and not ex.get("noballs")


def batter_faces_delivery(extras: dict[str, Any] | None) -> bool:
    """A wide is not a ball faced by the batter. A no-ball is a ball faced."""
    ex = extras or {}
    return not ex.get("wides")


def runs_conceded_by_bowler(delivery: dict[str, Any]) -> int:
    """Runs charged to the bowler: batter runs + wides + no-balls. Byes/leg-byes/penalties excluded."""
    ex = delivery.get("extras") or {}
    return int(delivery.get("batter_runs", 0) or 0) + int(ex.get("wides", 0) or 0) + int(ex.get("noballs", 0) or 0)


def is_team_wicket(kind: str) -> bool:
    return kind not in NON_WICKET_DISMISSALS


def is_bowler_wicket(kind: str) -> bool:
    return kind in BOWLER_WICKET_KINDS


# --------------------------------------------------------------------------
# Rates
# --------------------------------------------------------------------------
def strike_rate(runs: int, balls: int) -> float | None:
    return round(runs * 100.0 / balls, 2) if balls > 0 else None


def batting_average(runs: int, dismissals: int) -> float | None:
    return round(runs / dismissals, 2) if dismissals > 0 else None


def economy_rate(runs_conceded: int, balls: int, balls_per_over: int = 6) -> float | None:
    if balls <= 0:
        return None
    overs = balls / balls_per_over
    return round(runs_conceded / overs, 2)


def bowling_average(runs_conceded: int, wickets: int) -> float | None:
    return round(runs_conceded / wickets, 2) if wickets > 0 else None


def bowling_strike_rate(balls: int, wickets: int) -> float | None:
    return round(balls / wickets, 2) if wickets > 0 else None


# --------------------------------------------------------------------------
# Phases
# --------------------------------------------------------------------------
PHASE_RANGES: dict[str, list[tuple[str, int, int | None]]] = {
    "T20": [("powerplay", 0, 5), ("middle", 6, 14), ("death", 15, None)],
    "ODI": [("powerplay", 0, 9), ("middle", 10, 39), ("death", 40, None)],
    "ODM": [("powerplay", 0, 9), ("middle", 10, 39), ("death", 40, None)],
    "ITA": [("powerplay", 0, 5), ("middle", 6, 14), ("death", 15, None)],
}
PHASE_LABELS = {
    "T20": ("Powerplay (overs 1-6)", "Middle (overs 7-15)", "Death (overs 16-20)"),
    "ODI": ("Powerplay (overs 1-10)", "Middle (overs 11-40)", "Death (overs 41-50)"),
}


def phases_for_format(match_type: str) -> list[tuple[str, int, int | None]] | None:
    return PHASE_RANGES.get((match_type or "").upper())


def phase_for_over(over_number: int, match_type: str) -> str | None:
    ranges = phases_for_format(match_type)
    if not ranges:
        return None
    for name, start, end in ranges:
        if over_number >= start and (end is None or over_number <= end):
            return name
    return None


# --------------------------------------------------------------------------
# Batting / bowling cards
# --------------------------------------------------------------------------
@dataclass
class BattingLine:
    player: str
    position: int = 0
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    dots: int = 0
    not_out: bool = True
    dismissal_kind: str = ""
    bowler: str = ""
    fielders: list[str] = field(default_factory=list)
    batted: bool = True

    @property
    def strike_rate(self) -> float | None:
        return strike_rate(self.runs, self.balls)

    def to_dict(self) -> dict[str, Any]:
        return {
            "player": self.player, "position": self.position, "runs": self.runs, "balls": self.balls,
            "fours": self.fours, "sixes": self.sixes, "dots": self.dots, "not_out": self.not_out,
            "dismissal_kind": self.dismissal_kind, "bowler": self.bowler, "fielders": self.fielders,
            "batted": self.batted, "strike_rate": self.strike_rate,
        }


@dataclass
class BowlingLine:
    player: str
    balls: int = 0
    runs_conceded: int = 0
    wickets: int = 0
    maidens: int = 0
    dots: int = 0
    wides: int = 0
    noballs: int = 0
    fours_conceded: int = 0
    sixes_conceded: int = 0

    @property
    def overs(self) -> str:
        return balls_to_overs(self.balls)

    @property
    def economy(self) -> float | None:
        return economy_rate(self.runs_conceded, self.balls)

    def to_dict(self) -> dict[str, Any]:
        return {
            "player": self.player, "overs": self.overs, "balls": self.balls,
            "runs_conceded": self.runs_conceded, "wickets": self.wickets, "maidens": self.maidens,
            "dots": self.dots, "wides": self.wides, "noballs": self.noballs,
            "fours_conceded": self.fours_conceded, "sixes_conceded": self.sixes_conceded,
            "economy": self.economy,
        }


def analyze_innings(deliveries: Iterable[dict[str, Any]], balls_per_over: int = 6) -> dict[str, Any]:
    """Build a full scorecard analysis for one innings from its deliveries."""
    deliveries = list(deliveries)
    batting: "OrderedDict[str, BattingLine]" = OrderedDict()
    bowling: "OrderedDict[str, BowlingLine]" = OrderedDict()
    bowling_by_player: dict[str, BowlingLine] = bowling
    over_tracker: dict[tuple[str, int], list[int]] = {}  # (bowler, over) -> [legal_balls, conceded]
    fall_of_wickets: list[dict[str, Any]] = []
    partnerships: list[dict[str, Any]] = []
    total_runs = 0
    total_wickets = 0
    legal_balls = 0
    extras_totals = {k: 0 for k in EXTRA_KEYS}

    def ensure_batter(name: str) -> BattingLine:
        if name not in batting:
            batting[name] = BattingLine(player=name, position=len(batting) + 1)
        return batting[name]

    # partnership state
    partnership_start_runs = 0
    partnership_start_balls = 0
    partnership_batters: list[str] = []
    wicket_number = 0

    for d in deliveries:
        batter = d["batter"]
        non_striker = d.get("non_striker") or ""
        bowler = d["bowler"]
        ex = parse_extras(d.get("extras"))
        batter_runs = int(d.get("batter_runs", 0) or 0)
        extra_runs = int(d.get("extra_runs", 0) or 0)
        delivery_runs = int(d.get("total_runs", batter_runs + extra_runs) or 0)
        wickets = d.get("wickets") or []

        bl = ensure_batter(batter)
        if non_striker:
            ensure_batter(non_striker)
        # The two batters at the crease on this delivery are the active pair.
        if non_striker:
            partnership_batters = [batter, non_striker]

        bw = bowling_by_player.get(bowler)
        if bw is None:
            bw = BowlingLine(player=bowler)
            bowling[bowler] = bw

        # batter
        faced = batter_faces_delivery(ex)
        if faced:
            bl.balls += 1
            if batter_runs == 0:
                bl.dots += 1
        bl.runs += batter_runs
        if batter_runs == 4:
            bl.fours += 1
        elif batter_runs == 6:
            bl.sixes += 1

        # bowler
        legal = is_legal_delivery(ex)
        conceded = runs_conceded_by_bowler(d)
        bw.runs_conceded += conceded
        if ex["wides"]:
            bw.wides += ex["wides"]
        if ex["noballs"]:
            bw.noballs += ex["noballs"]
        if batter_runs == 4:
            bw.fours_conceded += 1
        elif batter_runs == 6:
            bw.sixes_conceded += 1
        if legal:
            bw.balls += 1
            legal_balls += 1
            if conceded == 0:
                bw.dots += 1

        tracker = over_tracker.setdefault((bowler, int(d["over_number"])), [0, 0])
        if legal:
            tracker[0] += 1
        tracker[1] += conceded

        for k in EXTRA_KEYS:
            extras_totals[k] += ex[k]
        total_runs += delivery_runs

        # wickets
        for w in wickets:
            kind = w.get("kind", "unknown")
            player_out = w.get("player_out") or batter
            fielders = list(w.get("fielder_names") or [])
            out_line = ensure_batter(player_out)
            if is_team_wicket(kind):
                out_line.not_out = False
                out_line.dismissal_kind = kind
                out_line.bowler = bowler
                out_line.fielders = fielders
                total_wickets += 1
                wicket_number += 1
                if is_bowler_wicket(kind):
                    bw.wickets += 1
                fall_of_wickets.append({
                    "wicket": total_wickets,
                    "score": total_runs,
                    "over": balls_to_overs(legal_balls, balls_per_over),
                    "ball_in_over": d.get("ball_in_over"),
                    "player_out": player_out,
                    "kind": kind,
                })
                p_runs = total_runs - partnership_start_runs
                p_balls = legal_balls - partnership_start_balls
                b1, b2 = (partnership_batters + [batter, non_striker])[:2]
                partnerships.append({
                    "wicket": wicket_number,
                    "batter1": b1,
                    "batter2": b2,
                    "runs": p_runs,
                    "balls": p_balls,
                    "unbroken": False,
                })
                partnership_start_runs = total_runs
                partnership_start_balls = legal_balls
                # Next partnership starts with the batter still at the crease and the incoming batter.
                survivors = [batter, non_striker]
                if player_out in survivors:
                    survivors.remove(player_out)
                partnership_batters = survivors + [""]

    # Unbroken partnership
    b1, b2 = (partnership_batters + ["", ""])[:2]
    partnerships.append({
        "wicket": total_wickets + 1,
        "batter1": b1,
        "batter2": b2,
        "runs": total_runs - partnership_start_runs,
        "balls": legal_balls - partnership_start_balls,
        "unbroken": True,
    })

    for bw in bowling.values():
        for (bowler_name, _over), (ov_balls, ov_runs) in over_tracker.items():
            if bowler_name == bw.player and ov_balls >= balls_per_over and ov_runs == 0:
                bw.maidens += 1

    overs = balls_to_overs(legal_balls, balls_per_over)
    return {
        "batting": [b.to_dict() for b in batting.values()],
        "bowling": [b.to_dict() for b in bowling.values()],
        "fall_of_wickets": fall_of_wickets,
        "partnerships": partnerships,
        "total_runs": total_runs,
        "total_wickets": total_wickets,
        "legal_balls": legal_balls,
        "overs": overs,
        "extras": extras_totals,
        "run_rate": round(total_runs / (legal_balls / balls_per_over), 2) if legal_balls else None,
    }


def best_bowling_figures(figures: Iterable[tuple[int, int]]) -> tuple[int, int] | None:
    """Best bowling from (wickets, runs_conceded) pairs: most wickets, then fewest runs."""
    items = list(figures)
    if not items:
        return None
    return sorted(items, key=lambda x: (-x[0], x[1]))[0]


def count_batting_milestones(scores: Iterable[int]) -> dict[str, int]:
    scores = list(scores)
    return {
        "thirties": sum(1 for s in scores if 30 <= s < 50),
        "fifties": sum(1 for s in scores if 50 <= s < 100),
        "hundreds": sum(1 for s in scores if 100 <= s < 200),
        "double_hundreds": sum(1 for s in scores if s >= 200),
        "ducks": sum(1 for s in scores if s == 0),
    }


def format_result_text(info_outcome: dict[str, Any], teams: list[str], winner_name: str | None) -> tuple[str, str]:
    """Return (result_code, human text) from a Cricsheet outcome block."""
    outcome = info_outcome or {}
    if winner_name:
        by = outcome.get("by") or {}
        parts = []
        if by.get("innings"):
            parts.append(f"an innings and {by.get('runs', 0)} run(s)")
        elif "runs" in by:
            parts.append(f"{by['runs']} run(s)")
        elif "wickets" in by:
            parts.append(f"{by['wickets']} wicket(s)")
        method = outcome.get("method")
        suffix = f" ({method})" if method else ""
        if parts:
            return "win", f"{winner_name} won by {' '.join(parts)}{suffix}"
        return "win", f"{winner_name} won{suffix}"
    if outcome.get("result") == "tie":
        return "tie", "Match tied"
    if outcome.get("result") == "draw":
        return "draw", "Match drawn"
    if outcome.get("result") == "no result":
        return "no_result", "No result"
    return "unknown", "Result not recorded"
