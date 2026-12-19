"""Unit tests for the cricket statistics engine (pure functions)."""
import pytest

from app.statistics.engine import (
    analyze_innings,
    balls_to_overs,
    batting_average,
    best_bowling_figures,
    bowling_average,
    bowling_strike_rate,
    count_batting_milestones,
    economy_rate,
    format_result_text,
    is_bowler_wicket,
    is_legal_delivery,
    is_team_wicket,
    overs_to_balls,
    phase_for_over,
    runs_conceded_by_bowler,
    strike_rate,
)


def d(**kw):
    base = {"over_number": 0, "ball_in_over": 1, "batter": "A", "non_striker": "B", "bowler": "X",
            "batter_runs": 0, "extra_runs": 0, "total_runs": 0, "extras": {}, "wickets": []}
    base.update(kw)
    base["total_runs"] = kw.get("total_runs", base["batter_runs"] + base["extra_runs"])
    return base


def test_over_notation_and_legal_balls():
    assert balls_to_overs(0) == "0.0"
    assert balls_to_overs(6) == "1.0"
    assert balls_to_overs(10) == "1.4"
    assert overs_to_balls("1.4") == 10
    assert overs_to_balls("12.0") == 72
    assert overs_to_balls("0.5") == 5
    with pytest.raises(ValueError):
        overs_to_balls("1.6")
    assert is_legal_delivery({}) is True
    assert is_legal_delivery({"wides": 1}) is False
    assert is_legal_delivery({"noballs": 1}) is False
    assert is_legal_delivery({"byes": 2}) is True
    assert is_legal_delivery({"legbyes": 4}) is True
    assert is_legal_delivery({"penalty": 5}) is True


def test_rates():
    assert strike_rate(50, 40) == 125.0
    assert strike_rate(0, 0) is None
    assert batting_average(100, 4) == 25.0
    assert batting_average(100, 0) is None
    assert economy_rate(60, 60) == 6.0
    assert economy_rate(10, 3) == 20.0
    assert bowling_average(40, 4) == 10.0
    assert bowling_average(40, 0) is None
    assert bowling_strike_rate(24, 4) == 6.0


def test_runs_conceded_and_wicket_rules():
    assert runs_conceded_by_bowler(d(batter_runs=4)) == 4
    assert runs_conceded_by_bowler(d(batter_runs=0, extras={"wides": 1})) == 1
    assert runs_conceded_by_bowler(d(batter_runs=1, extras={"noballs": 1})) == 2
    assert runs_conceded_by_bowler(d(batter_runs=0, extras={"byes": 4})) == 0
    assert runs_conceded_by_bowler(d(batter_runs=0, extras={"legbyes": 4})) == 0
    for kind in ("bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"):
        assert is_bowler_wicket(kind), kind
    for kind in ("run out", "retired hurt", "obstructing the field", "timed out"):
        assert not is_bowler_wicket(kind), kind
    assert is_team_wicket("run out") is True
    assert is_team_wicket("retired hurt") is False


def test_innings_analysis_with_extras_wickets_and_maiden():
    deliveries = [
        # over 0 (bowler X): wide, four, dot, wicket, dot, dot, no-ball -> only 5 legal balls? add one more legal
        d(over_number=0, ball_in_over=1, batter="A", non_striker="B", bowler="X", batter_runs=0, extra_runs=1, extras={"wides": 1}),
        d(over_number=0, ball_in_over=2, batter="A", non_striker="B", bowler="X", batter_runs=4),
        d(over_number=0, ball_in_over=3, batter="A", non_striker="B", bowler="X", batter_runs=0, extra_runs=4, extras={"byes": 4}),
        d(over_number=0, ball_in_over=4, batter="A", non_striker="B", bowler="X", batter_runs=0, wickets=[{"player_out": "A", "kind": "bowled"}]),
        d(over_number=0, ball_in_over=5, batter="C", non_striker="B", bowler="X", batter_runs=0),
        d(over_number=0, ball_in_over=6, batter="C", non_striker="B", bowler="X", batter_runs=0),
        d(over_number=0, ball_in_over=7, batter="C", non_striker="B", bowler="X", batter_runs=0),
        # over 1 (bowler Y): a maiden of 6 legal balls
        *[d(over_number=1, ball_in_over=i, batter=("C" if i < 5 else "D"), non_striker=("D" if i < 5 else "C"), bowler="Y", batter_runs=0) for i in range(1, 7)],
        # over 2 (bowler X): six, stumped off wide (not bowler wicket), run out (not bowler wicket), single to D
        d(over_number=2, ball_in_over=1, batter="C", non_striker="D", bowler="X", batter_runs=6),
        d(over_number=2, ball_in_over=2, batter="D", non_striker="C", bowler="X", batter_runs=0, extra_runs=1, extras={"wides": 1}, wickets=[{"player_out": "D", "kind": "stumped"}]),
        d(over_number=2, ball_in_over=3, batter="C", non_striker="D", bowler="X", batter_runs=1, wickets=[{"player_out": "D", "kind": "run out"}]),
        d(over_number=2, ball_in_over=4, batter="C", non_striker="D", bowler="X", batter_runs=1),
        d(over_number=2, ball_in_over=5, batter="C", non_striker="D", bowler="X", batter_runs=0),
        d(over_number=2, ball_in_over=6, batter="C", non_striker="D", bowler="X", batter_runs=0),
    ]
    card = analyze_innings(deliveries, balls_per_over=6)
    bat = {b["player"]: b for b in card["batting"]}
    bowl = {b["player"]: b for b in card["bowling"]}

    # Team totals: 1 wide + 4 + 4 byes + 6 + 1 wide + 1 + 1 = 18 runs; wickets: A bowled, D stumped, D run out = 3
    assert card["total_runs"] == 18
    assert card["total_wickets"] == 3
    assert card["extras"] == {"wides": 2, "noballs": 0, "byes": 4, "legbyes": 0, "penalty": 0}
    # legal balls: over0 6, over1 6, over2 5 = 17 -> 2.5
    assert card["legal_balls"] == 17
    assert card["overs"] == "2.5"

    # Batter A: faced 3 balls (wide not faced; byes ball IS faced), 4 runs, out bowled
    assert bat["A"]["balls"] == 3
    assert bat["A"]["runs"] == 4
    assert bat["A"]["fours"] == 1
    assert bat["A"]["not_out"] is False
    assert bat["A"]["dismissal_kind"] == "bowled"
    # Batter C: runs 6+1+1=8, not out
    assert bat["C"]["runs"] == 8
    assert bat["C"]["not_out"] is True
    assert bat["C"]["sixes"] == 1
    # Batter B never faced or was dismissed: not out with 0
    assert bat["B"]["not_out"] is True

    # Bowler X: legal balls over0 6 + over2 5 = 11; conceded: 1(wide)+4+0(byes)+0+0+0+0 + 6 +1(wide)+1(run out)+1+0+0 = 14
    x = bowl["X"]
    assert x["balls"] == 11
    assert x["overs"] == "1.5"
    assert x["runs_conceded"] == 14
    # Bowled and stumped are credited to X; the run out is not
    assert x["wickets"] == 2
    assert x["wides"] == 2
    assert x["maidens"] == 0
    # Bowler Y: 6 legal balls, 0 runs -> maiden
    y = bowl["Y"]
    assert y["balls"] == 6
    assert y["runs_conceded"] == 0
    assert y["maidens"] == 1
    assert y["wickets"] == 0
    assert y["dots"] == 6

    # Fall of wickets
    fow = card["fall_of_wickets"]
    assert [w["player_out"] for w in fow] == ["A", "D", "D"]
    assert fow[0]["score"] == 9  # 1 wide + 4 + 4 byes
    assert fow[0]["over"] == "0.3"  # legal balls so far: ball 2, ball 3, ball 4 (wicket) = 3
    # Partnerships: 3 completed + 1 unbroken
    assert len(card["partnerships"]) == 4
    assert card["partnerships"][-1]["unbroken"] is True
    assert sum(p["runs"] for p in card["partnerships"]) == 18
    assert sum(p["balls"] for p in card["partnerships"]) == 17


def test_fall_of_wicket_legal_ball_numbering():
    deliveries = [
        d(over_number=0, ball_in_over=1, batter="A", non_striker="B", bowler="X", batter_runs=1),
        d(over_number=0, ball_in_over=2, batter="A", non_striker="B", bowler="X", batter_runs=0, extra_runs=1, extras={"wides": 1}),
        d(over_number=0, ball_in_over=3, batter="B", non_striker="A", bowler="X", batter_runs=0, wickets=[{"player_out": "B", "kind": "caught", "fielder_names": ["Z"]}]),
    ]
    card = analyze_innings(deliveries)
    assert card["fall_of_wickets"][0]["over"] == "0.2"
    assert card["fall_of_wickets"][0]["score"] == 2
    bat = {b["player"]: b for b in card["batting"]}
    assert bat["B"]["dismissal_kind"] == "caught"
    assert bat["B"]["fielders"] == ["Z"]
    bowl = {b["player"]: b for b in card["bowling"]}
    assert bowl["X"]["wickets"] == 1


def test_retired_hurt_is_not_a_wicket():
    deliveries = [
        d(over_number=0, ball_in_over=1, batter="A", non_striker="B", bowler="X", batter_runs=2),
        d(over_number=0, ball_in_over=2, batter="A", non_striker="B", bowler="X", batter_runs=1, wickets=[{"player_out": "B", "kind": "retired hurt"}]),
    ]
    card = analyze_innings(deliveries)
    bat = {b["player"]: b for b in card["batting"]}
    assert card["total_wickets"] == 0
    assert bat["B"]["not_out"] is True
    assert card["fall_of_wickets"] == []
    assert {b["player"]: b for b in card["bowling"]}["X"]["wickets"] == 0


def test_best_bowling_milestones_and_results():
    assert best_bowling_figures([(3, 20), (5, 40), (5, 12), (0, 5)]) == (5, 12)
    assert best_bowling_figures([]) is None
    m = count_batting_milestones([0, 34, 50, 99, 100, 150, 200])
    assert m == {"thirties": 1, "fifties": 2, "hundreds": 2, "double_hundreds": 1, "ducks": 1}
    code, text = format_result_text({"by": {"wickets": 8}, "winner": "Beta XI"}, ["Alpha XI", "Beta XI"], "Beta XI")
    assert code == "win" and text == "Beta XI won by 8 wicket(s)"
    code, text = format_result_text({"by": {"innings": 1, "runs": 209}, "winner": "England"}, ["A", "B"], "England")
    assert "innings and 209" in text
    assert format_result_text({"result": "tie"}, ["A", "B"], None)[0] == "tie"
    assert format_result_text({"result": "no result"}, ["A", "B"], None) == ("no_result", "No result")
    assert format_result_text({"result": "draw"}, ["A", "B"], None)[0] == "draw"


def test_phase_lookup():
    assert phase_for_over(0, "T20") == "powerplay"
    assert phase_for_over(5, "T20") == "powerplay"
    assert phase_for_over(6, "T20") == "middle"
    assert phase_for_over(14, "T20") == "middle"
    assert phase_for_over(15, "T20") == "death"
    assert phase_for_over(19, "T20") == "death"
    assert phase_for_over(9, "ODI") == "powerplay"
    assert phase_for_over(10, "ODI") == "middle"
    assert phase_for_over(40, "ODI") == "death"
    assert phase_for_over(3, "Test") is None


def _ball(over, ball, batter, non_striker, bowler, runs=0, wickets=None):
    return {
        "over_number": over, "ball_in_over": ball, "batter": batter, "non_striker": non_striker,
        "bowler": bowler, "batter_runs": runs, "extra_runs": 0, "total_runs": runs,
        "extras": {"wides": 0, "noballs": 0, "byes": 0, "legbyes": 0, "penalty": 0},
        "wickets": wickets or [],
    }


def test_partnerships_track_incoming_batters():
    deliveries = [
        _ball(0, 1, "A", "B", "X", 1),
        _ball(0, 2, "B", "A", "X", 4),
        _ball(0, 3, "A", "B", "X", 0, [{"kind": "bowled", "player_out": "A"}]),
        _ball(0, 4, "C", "B", "X", 2),
        _ball(0, 5, "B", "C", "X", 0, [{"kind": "caught", "player_out": "B"}]),
        _ball(0, 6, "C", "D", "X", 3),
    ]
    card = analyze_innings(deliveries)
    parts = card["partnerships"]
    assert len(parts) == 3
    assert (parts[0]["wicket"], parts[0]["batter1"], parts[0]["batter2"], parts[0]["runs"]) == (1, "A", "B", 5)
    assert parts[1]["wicket"] == 2 and {parts[1]["batter1"], parts[1]["batter2"]} == {"B", "C"}
    assert parts[1]["runs"] == 2
    assert parts[2]["batter1"] == "C" and parts[2]["batter2"] == "D"
    assert parts[2]["runs"] == 3 and parts[2]["unbroken"] is True
