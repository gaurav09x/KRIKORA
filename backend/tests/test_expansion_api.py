"""API-level tests for the expansion router (/api/v1 insights).

Checks status codes, envelope shapes and honest empty states. Uses the same
synthetic seeded database as the service tests.
"""
from app.models import Innings, Player, Team, Venue


def _ids(db):
    return {
        "player": db.query(Player).filter(Player.name == "Aarav").one().id,
        "team": db.query(Team).filter(Team.name == "Alpha XI").one().id,
        "venue": db.query(Venue).first().id,
        "innings": db.query(Innings).order_by(Innings.id).first().id,
    }


def test_new_routes_are_registered(client):
    paths = client.get("/openapi.json").json()["paths"]
    for path in (
        "/api/v1/players/{player_id}/dna",
        "/api/v1/players/dna/compare",
        "/api/v1/simulations/chase",
        "/api/v1/rivalries/teams/{team_a_id}/{team_b_id}",
        "/api/v1/records/progression",
        "/api/v1/records/rarity",
        "/api/v1/records/watch",
        "/api/v1/investigations",
        "/api/v1/discoveries",
        "/api/v1/dream-teams",
        "/api/v1/knowledge/rules",
        "/api/v1/innings/{innings_id}/deliveries",
        "/api/v1/venues/search",
        "/api/v1/venues/compare",
        "/api/v1/cricket-atlas",
        "/api/v1/graph/{entity_type}/{entity_id}",
        "/api/v1/daily/briefing",
        "/api/v1/favorites",
        "/api/v1/predictions/status",
        "/api/v1/community/leaderboards",
    ):
        assert path in paths, path


def test_static_paths_win_over_parameterised_catalog_routes(client, db):
    # /records/progression must not be captured by the old /records/{topic} route.
    assert client.get("/api/v1/records/progression?category=highest_individual_score&format=T20").status_code == 200
    # /venues/search must not be captured by /venues/{venue_id}.
    assert client.get("/api/v1/venues/search?q=Test").status_code == 200
    assert client.get("/api/v1/records/eras").status_code == 200  # pre-existing route still works


def test_player_dna_endpoints(client, db):
    ids = _ids(db)
    r = client.get(f"/api/v1/players/{ids['player']}/dna?format=T20")
    assert r.status_code == 200
    body = r.json()
    assert body["record_type"] == "OFFICIAL" and body["player"]["id"] == ids["player"]
    assert body["career"]["batting"]["runs"] == 7

    other = db.query(Player).filter(Player.name == "Biren").one().id
    cmp = client.get(f"/api/v1/players/dna/compare?player_ids={ids['player']},{other}&format=T20")
    assert cmp.status_code == 200 and len(cmp.json()["players"]) == 2

    # Comparing a player with themselves is rejected, not silently padded.
    same = client.get(f"/api/v1/players/dna/compare?player_ids={ids['player']},{ids['player']}&format=T20")
    assert same.status_code == 400

    assert client.get("/api/v1/players/999999/dna").status_code == 404
    assert client.get("/api/v1/players/dna/compare?player_ids=1").status_code == 400
    assert client.get(f"/api/v1/players/{ids['player']}/dna?format=NONSENSE").status_code in (400, 422)


def test_simulation_endpoints(client, db):
    # Thin synthetic ball-by-ball data must be reported as a 400, not a fake number.
    thin = client.post("/api/v1/simulations/chase", json={
        "target": 60, "score": 24, "wickets_lost": 2, "overs_completed": 1.0,
        "overs_limit": 4, "format": "T20", "trials": 500,
    })
    assert thin.status_code == 400
    assert thin.json()["error"]["code"] == "BAD_REQUEST"

    bad = client.post("/api/v1/simulations/chase", json={
        "target": 20, "score": 24, "wickets_lost": 2, "overs_completed": 1.0, "overs_limit": 4,
    })
    assert bad.status_code == 400

    tour = client.post("/api/v1/simulations/tournament", json={
        "teams": ["A", "B", "C", "D"],
        "played": [{"team": "A", "points": 4}],
        "remaining": [{"home": "A", "away": "B"}],
        "qualify": 2, "trials": 300,
    })
    assert tour.status_code == 200
    assert tour.json()["record_type"] == "HYPOTHETICAL"

    model = client.get("/api/v1/simulations/model?format=T20")
    assert model.status_code == 400  # too few deliveries in the test DB
    assert model.json()["error"]["code"] == "BAD_REQUEST"


def test_rivalry_and_records_endpoints(client, db):
    ids = _ids(db)
    other = db.query(Team).filter(Team.name == "Beta XI").one().id
    h2h = client.get(f"/api/v1/rivalries/teams/{ids['team']}/{other}")
    assert h2h.status_code == 200 and h2h.json()["total_matches"] == 1

    listing = client.get("/api/v1/rivalries/teams?limit=5")
    assert listing.status_code == 200 and listing.json()["record_type"] == "OFFICIAL"

    prog = client.get("/api/v1/records/progression?category=highest_individual_score&format=T20")
    assert prog.status_code == 200 and prog.json()["changes"]

    rar = client.get("/api/v1/records/rarity?event=century&format=T20")
    assert rar.status_code == 200 and rar.json()["occurrences"] == 0
    assert client.get("/api/v1/records/rarity?event=nope").status_code == 400

    watch = client.get("/api/v1/records/watch?format=T20&limit=5")
    assert watch.status_code == 200 and "watch" in watch.json()


def test_investigation_and_discovery_endpoints(client, db):
    cat = client.get("/api/v1/investigations")
    assert cat.status_code == 200 and isinstance(cat.json(), list)

    run = client.post("/api/v1/investigations/query", json={
        "key": "best_average_at_venue",
        "params": {"venue_id": _ids(db)["venue"], "format": "T20", "min_innings": 1},
    })
    assert run.status_code == 200
    body = run.json()
    assert body["record_type"] == "OFFICIAL" and body["answer"]
    assert "coverage" in body

    bad = client.post("/api/v1/investigations/query", json={"key": "nope", "params": {}})
    assert bad.status_code == 400

    disc = client.get("/api/v1/discoveries?format=T20&limit=3")
    assert disc.status_code == 200 and disc.json()["record_type"] == "OFFICIAL"


def test_dream_team_endpoints_full_journey(client, db):
    pid = _ids(db)["player"]
    created = client.post("/api/v1/dream-teams", json={
        "name": "API XI", "owner_key": "api-tester", "format": "T20",
        "players": [{"player_id": pid, "role": "batter"}],
    })
    assert created.status_code == 201
    tid = created.json()["id"]

    got = client.get(f"/api/v1/dream-teams/{tid}")
    assert got.status_code == 200
    assert got.json()["team"]["id"] == tid and got.json()["team"]["name"] == "API XI"
    assert got.json()["record_type"] == "USER_CONTENT"  # evaluated team view

    patched = client.patch(f"/api/v1/dream-teams/{tid}?owner_key=api-tester",
                           json={"name": "API XI v2"})
    assert patched.status_code == 200
    assert client.get(f"/api/v1/dream-teams/{tid}").json()["team"]["name"] == "API XI v2"

    forbidden = client.patch(f"/api/v1/dream-teams/{tid}?owner_key=intruder", json={"name": "Nope"})
    assert forbidden.status_code in (400, 403)

    listed = client.get("/api/v1/dream-teams?owner_key=api-tester")
    assert listed.status_code == 200 and listed.json()["total"] == 1

    deleted = client.delete(f"/api/v1/dream-teams/{tid}?owner_key=api-tester")
    assert deleted.status_code == 200 and deleted.json()["deleted"] is True
    assert client.get(f"/api/v1/dream-teams/{tid}").status_code == 404


def test_knowledge_and_archaeology_endpoints(client, db):
    rules = client.get("/api/v1/knowledge/rules")
    assert rules.status_code == 200 and len(rules.json()["sections"]) >= 10
    assert client.get("/api/v1/knowledge/rules/bowling").status_code == 200
    missing = client.get("/api/v1/knowledge/rules/unknown-slug")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"
    assert client.get("/api/v1/knowledge/field").status_code == 200
    assert client.get("/api/v1/knowledge/bowling").status_code == 200
    assert client.get("/api/v1/knowledge/batting").status_code == 200

    ch = client.get("/api/v1/knowledge/challenges?topic=dismissals")
    assert ch.status_code == 200 and ch.json()["challenges"]
    assert "answer" not in ch.json()["challenges"][0]  # answers are never leaked

    ans = client.post("/api/v1/knowledge/challenges/answer",
                      json={"challenge_id": "field-1", "answer": "Wicketkeeper"})
    assert ans.status_code == 200 and ans.json()["correct"] is True

    inn = _ids(db)["innings"]
    deliveries = client.get(f"/api/v1/innings/{inn}/deliveries?page_size=5")
    assert deliveries.status_code == 200
    body = deliveries.json()
    assert body["available"] is True and len(body["deliveries"]) == 5
    assert client.get("/api/v1/innings/999999/deliveries").status_code == 404

    tp = client.get(f"/api/v1/innings/{inn}/turning-points")
    assert tp.status_code == 200 and tp.json()["available"] is True


def test_venue_atlas_graph_endpoints(client, db):
    ids = _ids(db)
    prof = client.get(f"/api/v1/venues/{ids['venue']}/universe")
    assert prof.status_code == 200 and prof.json()["matches_played"] == 2

    search = client.get("/api/v1/venues/search?q=Test")
    assert search.status_code == 200 and search.json()["total"] == 1

    too_few = client.get(f"/api/v1/venues/compare?venue_ids={ids['venue']}")
    assert too_few.status_code == 400

    atlas = client.get("/api/v1/cricket-atlas")
    assert atlas.status_code == 200 and atlas.json()["record_type"] == "OFFICIAL"

    overview = client.get("/api/v1/graph")
    assert overview.status_code == 200 and overview.json()["counts"]["matches"] == 2

    nb = client.get(f"/api/v1/graph/player/{ids['player']}?limit=10")
    assert nb.status_code == 200 and nb.json()["edges"]

    assert client.get("/api/v1/graph/banana/1").status_code == 400
    assert client.get("/api/v1/graph/search?q=a").status_code == 422


def test_daily_favourites_and_prediction_endpoints(client, db):
    brief = client.get("/api/v1/daily/briefing")
    assert brief.status_code == 200 and brief.json()["record_type"] == "OFFICIAL"

    ch = client.get("/api/v1/daily/challenge")
    assert ch.status_code == 200 and ch.json()["id"]
    assert "answer" not in ch.json()

    sub = client.post("/api/v1/daily/challenge/answer",
                      json={"owner_key": "api-tester", "answer": "definitely wrong"})
    assert sub.status_code == 200
    assert sub.json()["correct"] is False and sub.json()["correct_answer"]

    hist = client.get("/api/v1/daily/challenge/history?owner_key=api-tester")
    assert hist.status_code == 200 and hist.json()["attempts"]

    fav = client.post("/api/v1/favorites", json={
        "owner_key": "api-tester", "entity_type": "player", "entity_id": "1", "label": "Aarav",
    })
    assert fav.status_code == 201
    fid = fav.json()["favorite"]["id"]

    listed = client.get("/api/v1/favorites?owner_key=api-tester")
    assert listed.status_code == 200 and listed.json()["favorites"][0]["id"] == fid

    feed = client.get("/api/v1/favorites/feed?owner_key=api-tester")
    assert feed.status_code == 200 and feed.json()["items"]

    assert client.delete(f"/api/v1/favorites/{fid}?owner_key=api-tester").status_code == 200

    status = client.get("/api/v1/predictions/status")
    assert status.status_code == 200
    assert status.json()["status"] == "BLOCKED_BY_DATA"

    boards = client.get("/api/v1/community/leaderboards")
    assert boards.status_code == 200
    assert boards.json()["record_type"] == "COMMUNITY_UNVERIFIED"
    assert boards.json()["notice"]
    assert "batting" in boards.json() and "bowling" in boards.json()
