"""Tests for the added analysis services and endpoints."""
from app.models import Match, Player, Team
from app.services.analysis import (
    chase_defend,
    fall_of_wickets,
    partnership_leaders,
    player_timeline,
    run_rate_by_over,
    season_trends,
    team_squad,
)
from app.services.intelligence import answer_query
from app.services.matches import get_match, list_matches
from app.services.players import player_stats, player_profile
from app.services.stats_queries import StatsFilters
from app.services.teams import get_team
from app.services.venues import get_venue


def _player(db, name):
    return db.query(Player).filter(Player.name == name).one()


def test_partnerships_and_fall_of_wickets(db):
    data = partnership_leaders(db, StatsFilters(), limit=10)
    assert data["items"], "expected stored partnerships in synthetic fixtures"
    top = data["items"][0]
    assert top["runs"] > 0 and top["batter1"] and top["batter2"] and top["team"] and top["match_id"]
    assert data["items"] == sorted(data["items"], key=lambda x: -x["runs"])

    fow = fall_of_wickets(db, StatsFilters(), limit=10)
    assert fow["by_wicket"]
    assert all(w["sample_size"] >= 1 and w["average_score"] >= 0 for w in fow["by_wicket"])
    assert fow["by_wicket"][0]["wicket"] == 1
    # cumulative score grows with wicket number on average
    avg = [w["average_score"] for w in fow["by_wicket"]]
    assert avg == sorted(avg)
    # Synthetic fixtures lose at most 3 wickets, so no 5th-wicket collapses exist there.
    assert all(c["wicket"] >= 5 and c["match_id"] for c in fow["collapses"])


def test_chase_defend_from_matches(db):
    data = chase_defend(db, StatsFilters())
    s = data["summary"]
    assert s["matches"] == 2
    # Match 1: Alpha batted first, Beta chased and won. Match 2: Gamma batted first, Alpha chased and won.
    assert s["chasing_won"] == 2 and s["bat_first_won"] == 0
    assert s["chase_win_pct"] == 100.0
    teams = {t["team"]: t for t in data["teams"]}
    assert teams["Alpha XI"]["chasing_played"] == 1 and teams["Alpha XI"]["chasing_won"] == 1
    assert teams["Alpha XI"]["bat_first_played"] == 1 and teams["Alpha XI"]["bat_first_won"] == 0
    assert teams["Beta XI"]["chasing_won"] == 1
    assert s["average_first_innings_total"] == 18.0  # (24 + 12) / 2


def test_run_rate_by_over_and_trends(db):
    rr = run_rate_by_over(db, StatsFilters(format="T20"), max_overs=3)
    assert rr["sample_innings"] == 4
    overs = {o["over"]: o for o in rr["overs"]}
    assert set(overs) == {1, 2, 3}
    assert overs[1]["sample_innings"] == 4
    assert overs[1]["average_score_at_end"] > 0
    # cumulative average cannot go down
    ends = [overs[i]["average_score_at_end"] for i in sorted(overs)]
    assert ends == sorted(ends)

    tr = season_trends(db, StatsFilters(), limit=10)
    assert len(tr["items"]) == 1
    row = tr["items"][0]
    assert row["season"] == "2026" and row["matches"] == 2 and row["innings"] == 4
    assert row["runs"] == 24 + 25 + 12 + 13
    assert row["run_rate"] and row["average_innings_score"] == 18.5


def test_team_squad_and_competition_history(db):
    alpha = db.query(Team).filter(Team.name == "Alpha XI").one()
    squad = team_squad(db, alpha.id)
    names = {p["player"] for p in squad["items"]}
    assert "Biren" in names and "Aarav" in names
    assert all(p["matches"] >= 1 for p in squad["items"])
    assert squad["note"]
    only_bat = team_squad(db, alpha.id, format="ODI")
    assert only_bat["items"] == []

    profile = get_team(db, alpha.id)
    assert profile["competition_history"]
    ch = profile["competition_history"][0]
    assert ch["competition"] == "Synthetic T20 Cup" and ch["played"] == 2
    assert ch["seasons"] == ["2026"]


def test_player_team_split_timeline_and_team_history(db):
    aarav = _player(db, "Aarav")
    stats = player_stats(db, aarav.id, StatsFilters())
    team_split = stats["splits"]["team"]
    assert len(team_split) == 1 and team_split[0]["name"] == "Alpha XI"
    assert team_split[0]["batting"]["runs"] == 7

    tl = player_timeline(db, aarav.id, limit=20)
    assert tl["items"] and tl["player"]["name"]
    types = {e["type"] for e in tl["items"]}
    assert types == {"batting", "bowling"}
    dates = [e["match_date"] for e in tl["items"]]
    assert dates == sorted(dates, reverse=True)

    profile = player_profile(db, aarav.id)
    assert profile["timeline"] and len(profile["timeline"]) <= 24


def test_match_charts_and_venue_results(db):
    m = list_matches(db, sort="date_asc")["items"][0]
    detail = get_match(db, m["id"])
    charts = detail["charts"]["innings"]
    assert len(charts) == 2
    first = charts[0]
    assert first["batting_team"] == "Alpha XI"
    assert first["overs"][-1]["cumulative"] == sum(o["runs"] for o in first["overs"])
    assert first["overs"][0]["over"] == 1

    venue = db.query(Match).first().venue_id
    v = get_venue(db, venue)
    assert v["results"]["decided"] == 2 and v["results"]["chasing_won"] == 2
    assert v["highest_totals"][0]["runs"] == 25


def test_new_api_endpoints(client):
    assert client.get("/api/v1/statistics/partnerships?limit=5").json()["items"]
    assert client.get("/api/v1/statistics/fall-of-wickets").json()["by_wicket"]
    assert client.get("/api/v1/statistics/chase?match_category=domestic").json()["summary"]["matches"] == 2
    assert client.get("/api/v1/statistics/run-rate?format=T20&max_overs=2").json()["overs"]
    assert client.get("/api/v1/statistics/trends").json()["items"][0]["season"] == "2026"
    alpha_id = client.get("/api/v1/teams?q=Alpha").json()["items"][0]["id"]
    assert client.get(f"/api/v1/teams/{alpha_id}/squad").json()["items"]
    pid = client.get("/api/v1/players?q=Aarav").json()["items"][0]["id"]
    tl = client.get(f"/api/v1/players/{pid}/timeline").json()
    assert tl["items"]
    m = client.get("/api/v1/matches?sort=date_asc").json()["items"][0]
    assert client.get(f"/api/v1/matches/{m['id']}").json()["charts"]["innings"]
    assert client.get("/api/v1/teams/999999/squad").status_code == 404
    assert client.get("/api/v1/players/999999/timeline").status_code == 404


def test_extended_intelligence_queries(client):
    q = client.post("/api/v1/intelligence/query", json={"question": "Highest individual score in T20"}).json()
    assert q["supported"] is True and q["intent"] == "highest_scores"
    assert q["data"]["items"][0]["runs"] == 22
    q = client.post("/api/v1/intelligence/query", json={"question": "Highest partnership in T20"}).json()
    assert q["supported"] is True and q["intent"] == "partnerships"
    assert q["data"]["items"]
    q = client.post("/api/v1/intelligence/query", json={"question": "Who wins more, chasing or defending in T20?"}).json()
    assert q["supported"] is True and q["intent"] == "chase_defend"
    assert q["data"]["summary"]["chasing_won"] == 2
    q = client.post("/api/v1/intelligence/query", json={"question": "Head to head Alpha XI and Beta XI"}).json()
    assert q["supported"] is True and q["intent"] == "team_head_to_head"
    assert q["data"]["team_a"]["played"] == 1
    q = client.post("/api/v1/intelligence/query", json={"question": "How many runs has Eshan scored?"}).json()
    assert q["supported"] is True and q["intent"] == "player_career" and "22" in q["answer"]
    q = client.post("/api/v1/intelligence/query", json={"question": "Career stats of Aarav"}).json()
    assert q["supported"] is True and q["intent"] == "player_career"
