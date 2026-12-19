"""Statistical aggregation tests against the synthetic seeded database.

Expected values are hand-calculated from the two synthetic fixtures.
"""
import pytest

from app.models import Competition, Player, Team
from app.services.competitions import competition_leaders, get_competition, list_competitions, standings
from app.services.matches import get_match, list_matches
from app.services.players import compare_players, list_players, player_profile, player_stats
from app.services.records_service import records_overview
from app.services.search import unified_search
from app.services.stats_queries import StatsFilters, batting_leaders, bowling_leaders, matchup, phase_batting_leaders, phase_bowling_leaders
from app.services.teams import get_team, list_teams


def pid(db, name, cric_id=None):
    q = db.query(Player).filter(Player.name == name)
    if cric_id:
        q = q.filter(Player.cricsheet_id == cric_id)
    return q.one().id


def test_synthetic_fixture_totals_and_match_centre(db):
    matches = list_matches(db, page=1, page_size=10, sort="date_asc")
    assert matches["total"] == 2
    m1 = get_match(db, matches["items"][0]["id"])
    assert m1["teams"][0]["name"] == "Alpha XI"
    assert m1["outcome"]["winner"] == "Beta XI"
    assert m1["outcome"]["by_wickets"] == 10
    assert m1["toss"]["winner"] == "Alpha XI"
    assert m1["toss"]["decision"] == "bat"
    assert m1["venue"]["name"] == "Test Oval"
    assert m1["player_of_match"][0]["name"] == "Eshan"
    assert len(m1["innings"]) == 2
    inn1, inn2 = m1["innings"]
    assert inn1["total_runs"] == 24
    assert inn1["total_wickets"] == 3
    assert inn1["overs"] == "2.5"
    assert inn1["extras"] == {"wides": 1, "noballs": 1, "byes": 0, "legbyes": 0, "penalty": 0}
    assert inn2["total_runs"] == 25
    assert inn2["total_wickets"] == 0
    assert inn2["overs"] == "1.3"
    bat = {b["player"]: b for b in inn1["batting"]}
    assert bat["Biren"]["runs"] == 10 and bat["Biren"]["balls"] == 4 and bat["Biren"]["not_out"] is False
    assert bat["Biren"]["dismissal_kind"] == "bowled"
    assert bat["Chetan"]["runs"] == 9 and bat["Chetan"]["balls"] == 8 and bat["Chetan"]["not_out"] is True
    assert bat["Aarav"]["dismissal_kind"] == "run out"
    assert bat["Dev"]["dismissal_kind"] == "caught"
    assert bat["Dev"]["fielders"] == ["Farid"]
    bowl = {b["player"]: b for b in inn1["bowling"]}
    assert bowl["Eshan"]["overs"] == "0.5"
    assert bowl["Eshan"]["runs_conceded"] == 14
    assert bowl["Eshan"]["wickets"] == 1
    assert bowl["Eshan"]["wides"] == 1 and bowl["Eshan"]["noballs"] == 1
    assert bowl["Farid"]["overs"] == "1.0" and bowl["Farid"]["runs_conceded"] == 5
    assert bowl["Gagan"]["wickets"] == 1
    assert [w["player_out"] for w in inn1["fall_of_wickets"]] == ["Biren", "Aarav", "Dev"]
    assert [w["over"] for w in inn1["fall_of_wickets"]] == ["0.5", "2.4", "2.5"]
    assert m1["data"]["verification_status"] == "SOURCE_VERIFIED"
    assert m1["data"]["source"]["slug"] == "cricsheet"
    assert "Cricsheet" in m1["data"]["source"]["attribution"]

    with_deliveries = get_match(db, m1["id"], include_deliveries=True)
    assert len(with_deliveries["deliveries"]) == 28
    first = with_deliveries["deliveries"][0]
    assert first["batter"] == "Aarav" and first["bowler"] == "Eshan" and first["runs"] == 1

    # Match 2
    m2_id = matches["items"][1]["id"]
    m2 = get_match(db, m2_id)
    inn1, inn2 = m2["innings"]
    assert inn1["total_runs"] == 12 and inn1["total_wickets"] == 2 and inn1["overs"] == "2.0"
    assert inn2["total_runs"] == 13 and inn2["total_wickets"] == 0 and inn2["overs"] == "1.3"
    assert m2["outcome"]["winner"] == "Alpha XI"
    bowl2 = {b["player"]: b for b in inn1["bowling"]}
    assert bowl2["Biren"]["maidens"] == 1
    assert bowl2["Biren"]["overs"] == "1.0" and bowl2["Biren"]["runs_conceded"] == 0 and bowl2["Biren"]["wickets"] == 2
    assert bowl2["Aarav"]["runs_conceded"] == 12


def test_match_list_filters(db):
    t_alpha = db.query(Team).filter(Team.name == "Alpha XI").one().id
    assert list_matches(db, team_id=t_alpha)["total"] == 2
    t_gamma = db.query(Team).filter(Team.name == "Gamma XI").one().id
    assert list_matches(db, team_id=t_gamma)["total"] == 1
    comp = db.query(Competition).filter(Competition.name == "Synthetic T20 Cup").one()
    assert list_matches(db, competition_id=comp.id, season="2026")["total"] == 2
    assert list_matches(db, competition_id=comp.id, season="1999")["total"] == 0
    assert list_matches(db, format="ODI")["total"] == 0


def test_player_career_stats_and_splits(db):
    aarav = pid(db, "Aarav")
    stats = player_stats(db, aarav, StatsFilters())
    b = stats["batting"]
    assert b["innings"] == 2
    assert b["runs"] == 7
    assert b["balls_faced"] == 8
    assert b["not_outs"] == 1
    assert b["average"] == 7.0
    assert b["strike_rate"] == 87.5
    assert b["dots"] == 2
    assert b["high_score"] == 4
    assert b["highest_score_text"] == "4*"
    assert b["ducks"] == 0
    w = stats["bowling"]
    assert w["innings"] == 2
    assert w["balls"] == 12
    assert w["overs"] == "2.0"
    assert w["runs_conceded"] == 26
    assert w["wickets"] == 0
    assert w["economy"] == 13.0
    assert w["average"] is None
    assert w["best_bowling"] == "0/12"
    # Splits by venue / opponent / format / season
    venues = stats["splits"]["venue"]
    assert len(venues) == 1 and venues[0]["name"] == "Test Oval"
    assert venues[0]["batting"]["runs"] == 7
    opponents = {s["name"]: s for s in stats["splits"]["opponent"]}
    assert opponents["Beta XI"]["batting"]["runs"] == 3
    assert opponents["Gamma XI"]["bowling"]["runs_conceded"] == 12
    assert stats["splits"]["season"][0]["name"] == "2026"
    assert stats["splits"]["format"][0]["name"] == "T20"

    # Biren
    biren = pid(db, "Biren")
    stats = player_stats(db, biren, StatsFilters())
    b, w = stats["batting"], stats["bowling"]
    assert b["runs"] == 19 and b["balls_faced"] == 10 and b["average"] == 19.0 and b["strike_rate"] == 190.0
    assert b["fours"] == 3 and b["sixes"] == 1 and b["dots"] == 5
    assert b["highest_score_text"] == "10"
    assert b["high_score_not_out"] is False
    assert w["balls"] == 9 and w["overs"] == "1.3"
    assert w["runs_conceded"] == 11 and w["wickets"] == 2
    assert w["average"] == 5.5
    assert w["economy"] == 7.33
    assert w["strike_rate"] == 4.5
    assert w["maidens"] == 1
    assert w["best_bowling"] == "2/0"

    # Eshan: one innings, not out -> average None
    eshan = pid(db, "Eshan")
    stats = player_stats(db, eshan, StatsFilters())
    assert stats["batting"]["runs"] == 22 and stats["batting"]["balls_faced"] == 6
    assert stats["batting"]["not_outs"] == 1 and stats["batting"]["average"] is None
    assert stats["batting"]["strike_rate"] == 366.67
    assert stats["batting"]["sixes"] == 2 and stats["batting"]["fours"] == 2
    assert stats["bowling"]["wickets"] == 1 and stats["bowling"]["economy"] == 16.8

    # Scope filters
    filtered = player_stats(db, aarav, StatsFilters(format="T20", opponent_id=db.query(Team).filter(Team.name == "Gamma XI").one().id))
    assert filtered["batting"]["runs"] == 4
    assert filtered["bowling"]["runs_conceded"] == 12
    none_scope = player_stats(db, aarav, StatsFilters(format="ODI"))
    assert none_scope["batting"] is None and none_scope["bowling"] is None


def test_phase_stats_from_deliveries(db):
    rows = phase_bowling_leaders(db, StatsFilters(format="T20"), "powerplay", "wickets", limit=10, min_balls=1)
    by_name = {r["player_name"]: r for r in rows}
    assert by_name["Biren"]["wickets"] == 2
    assert by_name["Biren"]["balls"] == 9
    assert by_name["Biren"]["economy"] == 7.33
    assert by_name["Eshan"]["wickets"] == 1
    assert by_name["Eshan"]["runs_conceded"] == 14
    assert by_name["Aarav"]["runs_conceded"] == 26
    bat = {r["player_name"]: r for r in phase_batting_leaders(db, StatsFilters(format="T20"), "powerplay", "runs", limit=10, min_balls=1)}
    assert bat["Eshan"]["runs"] == 22 and bat["Eshan"]["balls_faced"] == 6
    assert bat["Biren"]["runs"] == 19
    death = phase_bowling_leaders(db, StatsFilters(format="T20"), "death", "wickets", limit=10, min_balls=1)
    assert death == []  # no deliveries in overs 16-20 in the fixtures
    with pytest.raises(ValueError):
        phase_bowling_leaders(db, StatsFilters(), "death", "wickets")
    with pytest.raises(ValueError):
        phase_bowling_leaders(db, StatsFilters(format="Test"), "death", "wickets")
    with pytest.raises(ValueError):
        phase_bowling_leaders(db, StatsFilters(format="T20"), "powerplay", "unknown_metric")


def test_matchup(db):
    aarav = pid(db, "Aarav")
    biren = pid(db, "Biren")
    eshan = pid(db, "Eshan")
    mu = matchup(db, biren, eshan)
    assert mu["balls"] == 4
    assert mu["runs"] == 10
    assert mu["dismissals"] == 1
    assert mu["fours"] == 1 and mu["sixes"] == 1
    assert mu["strike_rate"] == 250.0
    assert mu["average"] == 10.0
    mu2 = matchup(db, aarav, eshan)
    assert mu2["balls"] == 1 and mu2["runs"] == 1 and mu2["dismissals"] == 0
    empty = matchup(db, aarav, biren)
    assert empty["deliveries"] == 0 and empty["sample_size"] == 0


def test_leaders_and_records(db):
    runs = batting_leaders(db, StatsFilters(format="T20"), "runs", limit=10)
    assert [r["player_name"] for r in runs[:3]] == ["Eshan", "Biren", "Chetan"]
    assert runs[0]["runs"] == 22 and runs[0]["innings"] == 1
    assert runs[0]["high_score_not_out"] is True and runs[0]["highest_score_text"] == "22*"
    biren_runs = next(r for r in runs if r["player_name"] == "Biren")
    assert biren_runs["high_score_not_out"] is False
    wkts = bowling_leaders(db, StatsFilters(format="T20"), "wickets", limit=10)
    assert wkts[0]["player_name"] == "Biren" and wkts[0]["wickets"] == 2
    econ = bowling_leaders(db, StatsFilters(format="T20"), "economy", limit=10, min_balls=6)
    assert econ[0]["economy"] == 5.0
    assert {econ[0]["player_name"], econ[1]["player_name"]} == {"Gagan", "Farid"}
    biren_row = next(r for r in econ if r["player_name"] == "Biren")
    assert biren_row["economy"] == 7.33
    sr = batting_leaders(db, StatsFilters(format="T20"), "strike_rate", limit=10, min_balls=4)
    assert sr[0]["player_name"] == "Eshan"
    rec = records_overview(db, StatsFilters(), limit=5)
    assert rec["highest_scores"][0]["player"] == "Eshan" and rec["highest_scores"][0]["runs"] == 22
    assert rec["best_bowling"][0]["player"] == "Biren" and rec["best_bowling"][0]["figures"] == "2/0"
    assert rec["most_runs"][0]["player_name"] == "Eshan"


def test_player_profile_and_compare(db):
    aarav = pid(db, "Aarav")
    profile = player_profile(db, aarav)
    assert profile["name"] == "Aarav"
    assert profile["cricsheet_id"] == "a0000001"
    assert "last_match_date" in profile["data_coverage"]
    assert "imported" in profile["data_coverage"]["note"].lower()
    by_fmt = {f["format"]: f for f in profile["career_by_format"]}
    assert by_fmt["T20"]["batting"]["runs"] == 7
    assert by_fmt["T20"]["bowling"]["balls"] == 12
    assert profile["records"]["highest_score"]["score"] == "4*"
    assert len(profile["recent_batting"]) == 2
    assert profile["recent_batting"][0]["match_date"] >= profile["recent_batting"][1]["match_date"]
    assert profile["recent_bowling"]
    cmp_ = compare_players(db, [aarav, pid(db, "Eshan")], StatsFilters(format="T20"))
    assert len(cmp_["players"]) == 2
    assert cmp_["players"][1]["batting"]["runs"] == 22


def test_teams_competitions_search(db):
    teams = list_teams(db, q="Alpha")
    assert teams["total"] == 1 and teams["items"][0]["matches"] == 2
    alpha = db.query(Team).filter(Team.name == "Alpha XI").one().id
    profile = get_team(db, alpha)
    assert profile["record"]["overall"]["played"] == 2
    assert profile["record"]["overall"]["won"] == 1 and profile["record"]["overall"]["lost"] == 1
    assert len(profile["head_to_head"]) == 2
    assert profile["top_run_scorers"][0]["player"] == "Biren"  # 19 runs for Alpha
    comp = db.query(Competition).filter(Competition.name == "Synthetic T20 Cup").one()
    comps = list_competitions(db, q="Synthetic")
    assert comps["total"] == 1
    detail = get_competition(db, comp.id)
    assert detail["total_matches"] == 2 and detail["seasons"][0]["season"] == "2026"
    table = standings(db, comp.id, "2026")
    assert table["available"] is True
    rows = {r["team"]: r for r in table["standings"]}
    assert rows["Beta XI"]["won"] == 1 and rows["Beta XI"]["played"] == 1
    assert rows["Alpha XI"]["won"] == 1 and rows["Alpha XI"]["lost"] == 1 and rows["Alpha XI"]["played"] == 2
    assert rows["Gamma XI"]["lost"] == 1
    assert rows["Beta XI"]["net_run_rate"] == 8.196
    assert rows["Alpha XI"]["net_run_rate"] == -2.033
    assert rows["Gamma XI"]["net_run_rate"] == -2.667
    assert [r["team"] for r in table["standings"]] == ["Beta XI", "Alpha XI", "Gamma XI"]
    leaders = competition_leaders(db, comp.id, "2026", "batting", "runs", limit=5)
    assert leaders["items"][0]["player_name"] == "Eshan"

    found = unified_search(db, "Eshan")
    assert found["groups"]["players"][0]["name"] == "Eshan"
    assert unified_search(db, "Alpha")["groups"]["teams"][0]["name"] == "Alpha XI"
    assert unified_search(db, "Test Oval")["groups"]["venues"][0]["name"] == "Test Oval"
    assert unified_search(db, "Synthetic")["groups"]["competitions"][0]["name"] == "Synthetic T20 Cup"
    assert unified_search(db, "highest score")["groups"]["records"][0]["key"] == "highest_scores"
    assert unified_search(db, "")["groups"]["players"] == []
