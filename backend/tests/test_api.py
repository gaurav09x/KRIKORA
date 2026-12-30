"""API integration tests against the synthetic seeded database."""
import uuid


def test_root_health_and_brand(client):
    r = client.get("/")
    assert r.status_code == 200
    body = r.json()
    assert body["brand"] == "KRIKORA"
    assert body["free"] is True and body["live_scoring_enabled"] is False
    h = client.get("/api/v1/health").json()
    assert h["status"] == "ok" and h["counts"]["matches"] == 2
    assert client.get("/openapi.json").status_code == 200


def test_matches_endpoints(client):
    listing = client.get("/api/v1/matches?sort=date_asc").json()
    assert listing["total"] == 2
    first = listing["items"][0]
    assert first["teams"][0]["name"] == "Alpha XI"
    assert first["record_type"] == "OFFICIAL"
    assert first["source"]["slug"] == "cricsheet"
    match_id = first["id"]
    detail = client.get(f"/api/v1/matches/{match_id}?include_deliveries=true").json()
    assert detail["outcome"]["winner"] == "Beta XI"
    assert len(detail["innings"]) == 2
    assert len(detail["deliveries"]) == 49 - 21  # match 1 only
    assert detail["data"]["source"]["attribution"]
    assert detail["data"]["has_ball_by_ball"] is True
    # Filters
    assert client.get("/api/v1/matches?format=ODI").json()["total"] == 0
    assert client.get("/api/v1/matches?gender=male&season=2026").json()["total"] == 2
    assert client.get("/api/v1/matches?date_from=2026-01-15").json()["total"] == 1
    # Category filter: the synthetic matches are club cricket (Synthetic T20 Cup)
    assert client.get("/api/v1/matches?category=domestic").json()["total"] == 2
    assert client.get("/api/v1/matches?category=international").json()["total"] == 0
    assert client.get("/api/v1/matches?category=league").json()["total"] == 0
    assert client.get("/api/v1/matches?category=international,league").json()["total"] == 0
    nearby = client.get("/api/v1/matches?category=nonsense")
    assert nearby.status_code == 400 and nearby.json()["error"]["code"] == "BAD_REQUEST"
    # Errors
    nf = client.get("/api/v1/matches/999999")
    assert nf.status_code == 404
    assert nf.json()["error"]["code"] == "NOT_FOUND"
    bad = client.get("/api/v1/matches?page=0")
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"


def test_matches_country_and_options(client, db):
    from app.models import Venue

    venue = db.query(Venue).first()
    venue.country = "Testland"
    db.commit()
    options = client.get("/api/v1/matches/options").json()
    assert options["formats"][0]["code"] == "T20"
    assert options["formats"][0]["label"] == "T20I"
    assert any(c["name"] == "Testland" and c["matches"] == 2 for c in options["countries"])
    listed = client.get("/api/v1/matches?country=Testland").json()
    assert listed["total"] == 2
    assert listed["items"][0]["country"] == "Testland"
    assert listed["items"][0]["venue"]["country"] == "Testland"
    assert client.get("/api/v1/matches?country=Nowhere").json()["total"] == 0
    venue.country = None
    db.commit()


def test_matches_category_league_and_domestic(client, db):
    from app.models import Competition

    comp = db.query(Competition).first()
    original_name, original_type = comp.name, comp.competition_type
    assert original_type == "club"
    try:
        assert client.get("/api/v1/matches?category=domestic").json()["total"] == 2
        assert client.get("/api/v1/matches?category=league").json()["total"] == 0
        assert client.get("/api/v1/matches?category=international,league").json()["total"] == 0
        comp.name = "Synthetic Premier League"
        db.commit()
        assert client.get("/api/v1/matches?category=league").json()["total"] == 2
        assert client.get("/api/v1/matches?category=domestic").json()["total"] == 0
        assert client.get("/api/v1/matches?category=international,league").json()["total"] == 2
        assert client.get("/api/v1/matches").json()["total"] == 2
    finally:
        comp.name, comp.competition_type = original_name, original_type
        db.commit()


def test_players_endpoints(client):
    players = client.get("/api/v1/players?q=Eshan").json()
    assert players["total"] == 1
    p = players["items"][0]
    assert p["matches"] == 1 and p["career_runs"] == 22
    profile = client.get(f"/api/v1/players/{p['id']}").json()
    assert profile["records"]["highest_score"]["score"] == "22*"
    assert profile["career_by_format"]
    stats = client.get(f"/api/v1/players/{p['id']}/stats?format=T20").json()
    assert stats["batting"]["runs"] == 22
    assert stats["bowling"]["wickets"] == 1
    assert stats["splits"]["format"][0]["name"] == "T20"
    # Compare
    biren = client.get("/api/v1/players?q=Biren").json()["items"][0]
    cmp_ = client.get(f"/api/v1/players/compare?player_ids={p['id']},{biren['id']}&format=T20").json()
    assert cmp_["players"][1]["batting"]["runs"] == 19
    insights = client.get(f"/api/v1/players/{p['id']}/insights").json()
    assert any(i["type"] == "milestone_watch" for i in insights["insights"])
    assert all(i["disclaimer"] for i in insights["insights"])


def test_teams_competitions_venues(client):
    teams = client.get("/api/v1/teams?q=Alpha").json()
    alpha_id = teams["items"][0]["id"]
    team = client.get(f"/api/v1/teams/{alpha_id}?format=T20").json()
    assert team["record"]["overall"]["played"] == 2
    venues = client.get("/api/v1/venues?q=Test").json()
    venue_id = venues["items"][0]["id"]
    vr = client.get(f"/api/v1/teams/{alpha_id}/venue-record?venue_id={venue_id}").json()
    assert vr["record"]["played"] == 2 and vr["sample_size"] == 2
    venue = client.get(f"/api/v1/venues/{venue_id}").json()
    assert venue["matches"] == 2 and venue["first_innings_sample"] == 2
    comps = client.get("/api/v1/competitions?q=Synthetic").json()
    comp_id = comps["items"][0]["id"]
    comp = client.get(f"/api/v1/competitions/{comp_id}").json()
    assert comp["seasons"][0]["season"] == "2026"
    table = client.get(f"/api/v1/competitions/{comp_id}/seasons/2026/standings").json()
    assert table["available"] is True
    assert table["standings"][0]["team"] == "Beta XI"
    leaders = client.get(f"/api/v1/competitions/{comp_id}/leaders?season=2026&kind=batting&metric=runs").json()
    assert leaders["items"][0]["player_name"] == "Eshan"


def test_statistics_records_and_search(client):
    filters = client.get("/api/v1/statistics/filters").json()
    assert "T20" in filters["formats"]
    leaders = client.get("/api/v1/statistics/leaders?category=batting&metric=runs&format=T20").json()
    assert leaders["items"][0]["player_name"] == "Eshan"
    phase = client.get("/api/v1/statistics/leaders?category=bowling&metric=wickets&format=T20&phase=powerplay&min_balls=1").json()
    assert phase["phase"] == "powerplay"
    assert phase["items"][0]["player_name"] == "Biren"
    assert client.get("/api/v1/statistics/leaders?category=bowling&metric=wickets&phase=death").status_code == 400
    assert client.get("/api/v1/statistics/leaders?category=batting&metric=bogus").status_code == 400
    player_ids = {p["name"]: p["id"] for p in client.get("/api/v1/players?page_size=100").json()["items"]}
    mu = client.get(f"/api/v1/statistics/matchups?batter_id={player_ids['Biren']}&bowler_id={player_ids['Eshan']}").json()
    assert mu["balls"] == 4 and mu["dismissals"] == 1
    assert client.get(f"/api/v1/statistics/matchups?batter_id=999999&bowler_id={player_ids['Eshan']}").status_code == 404
    rec = client.get("/api/v1/records").json()
    assert rec["highest_scores"][0]["player"] == "Eshan"
    assert client.get("/api/v1/records/best_bowling").json()["items"][0]["figures"] == "2/0"
    assert client.get("/api/v1/records/nonsense").status_code == 404
    found = client.get("/api/v1/search?q=Eshan").json()
    assert found["groups"]["players"][0]["name"] == "Eshan"
    match_search = client.get("/api/v1/search?q=Alpha%20XI%20Beta%20XI").json()
    assert match_search["groups"]["matches"]


def test_coverage_and_sources_endpoints(client):
    cov = client.get("/api/v1/coverage").json()
    assert cov["disclaimer"]
    fresh = client.get("/api/v1/coverage/freshness").json()
    assert "label" in fresh
    summary = client.get("/api/v1/coverage/summary").json()
    assert summary["formats"][0]["format"] == "T20"
    gaps = client.get("/api/v1/coverage/gaps").json()
    assert "items" in gaps
    export_json = client.get("/api/v1/coverage/export?format=json")
    assert export_json.status_code == 200 and export_json.json()["disclaimer"]
    export_csv = client.get("/api/v1/coverage/export?format=csv")
    assert export_csv.status_code == 200 and "scope_type" in export_csv.text
    sources = client.get("/api/v1/data-sources").json()
    slugs = {s["slug"]: s for s in sources["items"]}
    assert slugs["cricsheet"]["status"] == "APPROVED"
    assert "Open Data Commons" in slugs["cricsheet"]["license"]["name"]
    assert "Cricsheet" in sources["attribution"]
    runs = client.get("/api/v1/data-sources/import-runs").json()
    assert runs["items"] and runs["items"][0]["matches_inserted"] == 2


def test_live_is_honestly_disabled(client):
    status = client.get("/api/v1/live/status").json()
    assert status["live_scoring_enabled"] is False
    assert "not available" in status["message"].lower()
    assert status["community_scoring_available"] is True
    assert status["decision_evidence"]
    assert client.get("/api/v1/live/matches").json()["matches"] == []
    assert client.get("/api/v1/live/fixtures").json()["fixtures"] == []
    detail = client.get("/api/v1/live/match/abc").json()
    assert detail["enabled"] is False and detail["match"] is None


def test_live_lists_fall_back_to_last_good_call(monkeypatch, tmp_path):
    from app.services import live as live_svc

    live_svc._LAST_GOOD.clear()
    state = {"fail": False}

    class FakeProvider:
        slug = "cricketdata"
        display_name = "CricketData API (cricapi.com)"

        def status(self):
            return {"enabled": True, "provider": self.slug}

        def live_matches(self):
            if state["fail"]:
                raise ValueError("hits today exceeded hits limit")
            return [{"source_id": "m1", "priority": 10, "starting_at": "2026-12-28T08:00:00"}]

        def fixtures(self, days=7):
            if state["fail"]:
                raise ValueError("hits today exceeded hits limit")
            return [{"source_id": "f1", "priority": 10, "starting_at": "2026-12-29T08:00:00"}]

        def recent_matches(self, days=7):
            if state["fail"]:
                raise ValueError("hits today exceeded hits limit")
            return [{"source_id": "r1", "priority": 10, "starting_at": "2026-12-27T08:00:00"}]

    import json

    saved = tmp_path / "live_last_good.json"
    monkeypatch.setattr(live_svc, "_last_good_path", lambda: saved)
    monkeypatch.setattr(live_svc, "get_live_provider", lambda: FakeProvider())
    assert live_svc.live_matches()["matches"][0]["source_id"] == "m1"
    assert live_svc.live_fixtures(7)["fixtures"][0]["source_id"] == "f1"
    assert live_svc.live_recent(7)["matches"][0]["source_id"] == "r1"

    state["fail"] = True
    live = live_svc.live_matches()
    fixtures = live_svc.live_fixtures(7)
    recent = live_svc.live_recent(7)
    for res, field, sid in ((live, "matches", "m1"), (fixtures, "fixtures", "f1"), (recent, "matches", "r1")):
        assert res["provider"] == "cricketdata"
        assert res["provider_name"] == "CricketData API (cricapi.com)"
        assert res["stale"] is True and res["count"] == 1
        assert res[field][0]["source_id"] == sid
        assert "last successful call" in res["note"]
        assert res["cached_at"] == res["fetched_at"]
        assert "hits today exceeded" in res["error"]

    # The lists are saved to disk. After a restart (empty memory) the fallback still works.
    on_disk = json.loads(saved.read_text(encoding="utf-8"))
    assert set(on_disk) == {"live", "fixtures:7", "recent:7"}
    assert on_disk["live"]["items"][0]["source_id"] == "m1"
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False
    live = live_svc.live_matches()
    fixtures = live_svc.live_fixtures(7)
    recent = live_svc.live_recent(7)
    assert live["stale"] is True and live["matches"][0]["source_id"] == "m1"
    assert fixtures["stale"] is True and fixtures["fixtures"][0]["source_id"] == "f1"
    assert recent["stale"] is True and recent["matches"][0]["source_id"] == "r1"
    assert "last successful call" in live["note"]
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False


def test_live_success_after_restart_keeps_other_saved_lists(monkeypatch, tmp_path):
    import json

    from app.services import live as live_svc

    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False
    saved = tmp_path / "live_last_good.json"
    monkeypatch.setattr(live_svc, "_last_good_path", lambda: saved)
    state = {"mode": "all"}

    class FakeProvider:
        slug = "cricketdata"
        display_name = "CricketData API (cricapi.com)"

        def status(self):
            return {"enabled": True, "provider": self.slug}

        def _answer(self, sid, fail):
            if fail:
                raise ValueError("hits today exceeded hits limit")
            return [{"source_id": sid, "priority": 10, "starting_at": "2026-12-28T08:00:00"}]

        def live_matches(self):
            return self._answer("m1", state["mode"] == "none")

        def fixtures(self, days=7):
            return self._answer("f1", state["mode"] != "all")

        def recent_matches(self, days=7):
            return self._answer("r1", state["mode"] != "all")

    monkeypatch.setattr(live_svc, "get_live_provider", lambda: FakeProvider())
    # First run: all three lists succeed and are saved.
    live_svc.live_matches()
    live_svc.live_fixtures(7)
    live_svc.live_recent(7)

    # Restart: memory is empty, the file stays. Only the live list succeeds.
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False
    state["mode"] = "live_only"
    live = live_svc.live_matches()
    assert not live.get("stale") and live["matches"][0]["source_id"] == "m1"

    # The save must keep the other two lists on disk.
    on_disk = json.loads(saved.read_text(encoding="utf-8"))
    assert set(on_disk) == {"live", "fixtures:7", "recent:7"}
    assert on_disk["fixtures:7"]["items"][0]["source_id"] == "f1"
    assert on_disk["recent:7"]["items"][0]["source_id"] == "r1"
    assert on_disk["live"]["items"][0]["source_id"] == "m1"

    # After another restart the failed lists still come from the saved file.
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False
    state["mode"] = "none"
    fixtures = live_svc.live_fixtures(7)
    recent = live_svc.live_recent(7)
    assert fixtures["stale"] is True and fixtures["fixtures"][0]["source_id"] == "f1"
    assert recent["stale"] is True and recent["matches"][0]["source_id"] == "r1"
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False


def test_live_match_detail_maps_cricketdata_scorecard():
    from app.services import live as live_svc

    sample = {
        "id": "cd-uuid-1", "name": "Team A vs Team B, 1st T20", "matchType": "t20",
        "status": "Team A won by 3 runs", "venue": "Ground", "dateTimeGMT": "2026-12-28T08:15:00",
        "teams": ["Team A", "Team B"], "tossWinner": "team b", "tossChoice": "bowl",
        "matchWinner": "Team A", "matchStarted": True, "matchEnded": True,
        "score": [{"r": 198, "w": 8, "o": 20, "inning": "Team A Inning 1"}],
        "scorecard": [{"inning": "Team A Inning 1", "totals": {"R": 199, "O": 20, "W": 4, "RR": 9.95}, "extras": {"r": 12, "b": 1, "lb": 2, "w": 8, "nb": 1, "p": 0},
            "batting": [
                {"batsman": {"name": "P One"}, "dismissal": "catch", "dismissal-text": "c X b Y", "bowler": {"name": "B One"}, "r": 17, "b": 17, "4s": 2, "6s": 0, "sr": 100},
                {"batsman": {"name": "P Two"}, "dismissal-text": "not out", "r": 1, "b": 3, "4s": 0, "6s": 0, "sr": 33.33},
                {"batsman": {"name": "P Three"}, "dismissal-text": "batting", "r": 30, "b": 20, "4s": 3, "6s": 0, "sr": 150},
                {"batsman": {"name": "P Four"}, "dismissal-text": "did not bat", "r": 0, "b": 0, "4s": 0, "6s": 0, "sr": 0},
                {"batsman": "P Five", "dismissal-text": "b Z", "r": 4, "b": 2, "4s": 1, "6s": 0, "sr": 200}],
            "bowling": [{"bowler": {"name": "B One"}, "o": 3.4, "m": 0, "r": 16, "w": 1, "nb": 0, "wd": 1, "eco": 5.3},
                {"bowler": "B Two", "o": "2.5", "m": 0, "r": 10, "w": 0, "eco": 3.53}]}],
    }
    detail = live_svc._map_cd_scorecard(sample, "cd-uuid-1")
    assert detail["source_id"] == "cd-uuid-1"
    assert detail["toss"]["winner"] == "Team B" and detail["toss"]["decision"] == "bowl"
    assert detail["outcome"]["text"] == "Team A won by 3 runs"
    inn = detail["innings"][0]
    assert inn["batting_team"]["name"] == "Team A" and inn["bowling_team"]["name"] == "Team B"
    # The totals block (R, O, W, RR) is used before the score list.
    assert inn["total_runs"] == 199 and inn["total_wickets"] == 4 and inn["overs"] == "20"
    assert inn["run_rate"] == 9.95
    assert inn["batting"][0]["dismissal_kind"] == "c X b Y" and inn["batting"][0]["bowler"] == "B One"
    assert inn["batting"][1]["not_out"] is True and inn["batting"][1]["batted"] is True
    # "batting" means at the crease: not out, and no dismissal text on the card.
    assert inn["batting"][2]["not_out"] is True and inn["batting"][2]["dismissal_kind"] is None
    # "did not bat" is not shown as a batter who batted.
    assert inn["batting"][3]["batted"] is False and inn["batting"][3]["not_out"] is False
    assert inn["did_not_bat"] == ["P Four"]
    assert inn["extras"] == {"wides": 8, "noballs": 1, "byes": 1, "legbyes": 2, "penalty": 0, "total": 12, "other": 0}
    # A plain-string player name is still shown.
    assert inn["batting"][4]["player"] == "P Five" and inn["batting"][4]["dismissal_kind"] == "b Z"
    assert inn["bowling"][0]["balls"] == 22 and inn["bowling"][0]["wickets"] == 1
    # Overs sent as text "2.5" become 17 balls and keep the text "2.5".
    assert inn["bowling"][1]["player"] == "B Two" and inn["bowling"][1]["overs"] == "2.5"
    assert inn["bowling"][1]["balls"] == 17


def test_live_match_detail_maps_cricketdata_real_shape():
    from app.services import live as live_svc

    # Shape taken from a real finished CricketData match: lower-case team in
    # the innings label, a combined score label for the chase, empty extras
    # and totals blocks, and a catcher on each caught dismissal.
    sample = {
        "id": "cd-uuid-real", "name": "UP Kings vs Rajasthani Yodhas, Semi Final 1", "matchType": "t20",
        "status": "Rajasthani Yodhas won by 6 wkts", "venue": "Acharya Stadium, Bengaluru",
        "dateTimeGMT": "2026-12-28T13:30:00", "teams": ["UP Kings", "Rajasthani Yodhas"],
        "tossWinner": "up kings", "tossChoice": "bat", "matchWinner": "Rajasthani Yodhas",
        "matchStarted": True, "matchEnded": True,
        "score": [
            {"r": 57, "w": 7, "o": 9, "inning": "up kings Inning 1"},
            {"r": 61, "w": 4, "o": 7.4, "inning": "UP Kings,Rajasthani Yodhas Inning 1"},
        ],
        "scorecard": [{"inning": "up kings Inning 1", "totals": {}, "extras": {},
            "batting": [{"batsman": {"name": "Sonu Yadav"}, "dismissal": "catch",
                         "bowler": {"name": "Vishal Godara"}, "catcher": {"name": "Aamir Soyal"},
                         "dismissal-text": "c Aamir Soyal b Vishal Godara", "r": 2, "b": 3, "4s": 0, "6s": 0, "sr": 66.67}],
            "bowling": [{"bowler": {"name": "Manthan Ram"}, "o": 2, "m": 0, "r": 14, "w": 1, "nb": 0, "wd": 0, "eco": 7}]}],
    }
    detail = live_svc._map_cd_scorecard(sample, "cd-uuid-real")
    assert detail["toss"]["winner"] == "UP Kings"
    assert detail["outcome"]["winner"] == "Rajasthani Yodhas"
    assert detail["venue"]["name"] == "Acharya Stadium" and detail["venue"]["city"] == "Bengaluru"
    first, second = detail["innings"]
    # Lower-case label "up kings" matches the team "UP Kings"; the bowling team
    # is the other team, not the batting team itself.
    assert first["batting_team"]["name"] == "UP Kings" and first["bowling_team"]["name"] == "Rajasthani Yodhas"
    assert first["total_runs"] == 57 and first["total_wickets"] == 7 and first["overs"] == "9"
    assert first["extras"]["total"] == 0
    assert first["batting"][0]["bowler"] == "Vishal Godara" and first["batting"][0]["fielders"] == ["Aamir Soyal"]
    # The chase is only in the score list, so it is added as a summary innings.
    assert len(detail["innings"]) == 2
    assert second["batting_team"]["name"] == "Rajasthani Yodhas" and second["bowling_team"]["name"] == "UP Kings"
    assert second["total_runs"] == 61 and second["total_wickets"] == 4
    assert second["legal_balls"] == 46 and second["overs"] == "7.4"
    assert second["batting"] == [] and second["bowling"] == []


def test_live_match_detail_second_call_uses_cache(monkeypatch):
    from app.services import live as live_svc

    live_svc._CACHE.clear()
    provider = live_svc.CricketDataLiveProvider(api_key="test")
    fetched = []

    def fake_get(path, params=None):
        fetched.append((path, params))
        return {"status": "success", "data": {
            "id": "cd-uuid-2", "name": "Team A vs Team B", "matchType": "t20", "status": "Team A won",
            "dateTimeGMT": "2026-12-28T08:15:00", "teams": ["Team A", "Team B"],
            "matchStarted": True, "matchEnded": True, "score": [], "scorecard": [],
        }}

    monkeypatch.setattr(provider, "_get", fake_get)
    first = provider.match_detail("cd-uuid-2")
    second = provider.match_detail("cd-uuid-2")
    assert first["source_id"] == "cd-uuid-2"
    assert second == first
    assert fetched == [("/match_scorecard", {"id": "cd-uuid-2"})]
    entry = live_svc._CACHE["cricketdata:scorecard:cd-uuid-2"]
    assert isinstance(entry, tuple) and entry[1] == first
    live_svc._CACHE.clear()


def test_live_match_detail_falls_back_to_last_good_scorecard(monkeypatch, tmp_path):
    import json

    from app.services import live as live_svc

    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False
    saved = tmp_path / "live_last_good.json"
    monkeypatch.setattr(live_svc, "_last_good_path", lambda: saved)
    state = {"mode": "ok"}
    scorecard = {
        "source_id": "cd-1", "source": "cricketdata", "record_type": "live",
        "teams": [{"id": None, "name": "Team A"}, {"id": None, "name": "Team B"}],
        "innings": [{"innings_number": 1, "total_runs": 180, "total_wickets": 6}],
    }

    class FakeProvider:
        slug = "cricketdata"
        display_name = "CricketData API (cricapi.com)"

        def status(self):
            return {"enabled": True, "provider": self.slug}

        def match_detail(self, source_id):
            if source_id != "cd-1":
                return None
            if state["mode"] == "fail":
                raise ValueError("hits today exceeded hits limit")
            if state["mode"] == "none":
                return None
            return dict(scorecard)

    monkeypatch.setattr(live_svc, "get_live_provider", lambda: FakeProvider())

    good = live_svc.live_match_detail("cd-1")
    assert not good.get("stale") and good["match"]["source_id"] == "cd-1"

    # The scorecard is saved per match on disk.
    on_disk = json.loads(saved.read_text(encoding="utf-8"))
    assert set(on_disk) == {"detail:cd-1"}
    assert on_disk["detail:cd-1"]["items"][0]["source_id"] == "cd-1"

    # Restart, then the provider fails: the saved scorecard comes back as stale.
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False
    state["mode"] = "fail"
    stale = live_svc.live_match_detail("cd-1")
    assert stale["provider"] == "cricketdata"
    assert stale["provider_name"] == "CricketData API (cricapi.com)"
    assert stale["stale"] is True
    assert stale["match"] == scorecard
    assert stale["cached_at"] == stale["fetched_at"]
    assert "last successful call" in stale["note"]
    assert "Live scorecard from CricketData" in stale["note"]
    assert "hits today exceeded" in stale["error"]

    # A provider answer with no scorecard also falls back to the saved one.
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False
    state["mode"] = "none"
    empty = live_svc.live_match_detail("cd-1")
    assert empty["stale"] is True and empty["match"] == scorecard

    # A match with no saved scorecard still gives an error and no match.
    missing = live_svc.live_match_detail("cd-unknown")
    assert "match" in missing and missing["match"] is None
    assert "stale" not in missing
    assert "No live scorecard is available" in missing["error"]
    live_svc._LAST_GOOD.clear()
    live_svc._LAST_GOOD_LOADED = False


def test_match_insights_and_structured_query(client):
    m = client.get("/api/v1/matches?sort=date_asc").json()["items"][0]
    ins = client.get(f"/api/v1/matches/{m['id']}/insights").json()
    types = {i["type"] for i in ins["insights"]}
    assert {"match_summary", "top_batting", "best_bowling", "partnership", "innings_totals"} <= types
    for i in ins["insights"]:
        assert i["sample_size"] >= 1 and i["rule"] and i["disclaimer"]

    q = client.post("/api/v1/intelligence/query", json={"question": "Compare Eshan and Biren in T20"}).json()
    assert q["supported"] is True and q["intent"] == "compare_players"
    q = client.post("/api/v1/intelligence/query", json={"question": "Best death-over bowlers in T20"}).json()
    assert q["supported"] is True and q["intent"] == "phase_bowlers"
    q = client.post("/api/v1/intelligence/query", json={"question": "Show the record of Alpha XI at Test Oval"}).json()
    assert q["supported"] is True and q["data"]["record"]["played"] == 2
    q = client.post("/api/v1/intelligence/query", json={"question": "Most runs in the Synthetic T20 Cup"}).json()
    assert q["supported"] is True and q["data"]["items"][0]["player_name"] == "Eshan"
    q = client.post("/api/v1/intelligence/query", json={"question": "Who are the best spinners in ODI?"}).json()
    assert q["supported"] is False and "spin" in q["answer"].lower()
    q = client.post("/api/v1/intelligence/query", json={"question": "Predict the stock market"}).json()
    assert q["supported"] is False and q["supported_questions"]
    # Predictor not trained in the test DB -> honest 503
    model = client.get("/api/v1/intelligence/predict/model").json()
    if not model["trained"]:
        r = client.post("/api/v1/intelligence/predict/chase", json={"target": 180, "score": 90, "overs_completed": 10, "wickets_lost": 3})
        assert r.status_code == 503


def test_community_scoring_flow(client):
    created = client.post("/api/v1/community/matches", json={
        "title": "Sunday Club Match", "venue_text": "Village Ground", "team1_name": "Reds", "team2_name": "Blues",
        "team1_players": ["Ravi", "Sunil", "Manoj"], "team2_players": ["Ajay", "Vikram", "Deepak"],
        "overs_limit": 2, "scorer_name": "Scorer Sam",
    })
    assert created.status_code == 201
    body = created.json()
    match_id = body["match"]["id"]
    key = body["scorer_key"]
    headers = {"X-Scorer-Key": key}
    assert body["match"]["record_type"] == "COMMUNITY_UNVERIFIED"
    assert body["match"]["notice"]

    def ev(cid, **kw):
        payload = {"client_event_id": cid, "innings_number": kw.pop("innings_number", 1), "batter_name": kw.pop("batter", "Ravi"),
                   "bowler_name": kw.pop("bowler", "Ajay"), "non_striker_name": kw.pop("non_striker", "Sunil"), **kw}
        return client.post(f"/api/v1/community/matches/{match_id}/events", json=payload, headers=headers)

    # Wrong scorer key -> 403
    r = client.post(f"/api/v1/community/matches/{match_id}/events", json={"client_event_id": "wrong-key-event", "batter_name": "Ravi", "bowler_name": "Ajay", "batter_runs": 1}, headers={"X-Scorer-Key": "wrong"})
    assert r.status_code == 403
    # Validation: player not in squad -> 400
    assert ev("bad1", batter="Stranger", batter_runs=1).status_code == 400
    assert ev("bad2", batter_runs=9).status_code == 422
    assert ev("bad3", batter_runs=0, extra_type="wide", extra_runs=0).status_code == 400
    assert ev("bad4", batter_runs=0, wicket_kind="bowled", extra_type="wide", extra_runs=1).status_code == 400

    e1 = ev("ev-1", batter_runs=4)
    assert e1.status_code == 201
    assert e1.json()["event"]["over"] == 0 and e1.json()["event"]["ball"] == 1
    # Idempotent replay
    replay = ev("ev-1", batter_runs=4)
    assert replay.status_code == 201 and replay.json()["idempotent_replay"] is True
    assert replay.json()["scorecard"]["events_count"] == 1
    # wide does not advance legal ball count
    e2 = ev("ev-2", batter="Ravi", non_striker="Sunil", batter_runs=0, extra_type="wide", extra_runs=1)
    assert e2.json()["event"]["over"] == 0 and e2.json()["event"]["ball"] == 2
    e3 = ev("ev-3", batter="Ravi", non_striker="Sunil", batter_runs=1)
    assert e3.json()["event"]["over"] == 0 and e3.json()["event"]["ball"] == 3
    e4 = ev("ev-4", batter="Sunil", bowler="Ajay", non_striker="Ravi", batter_runs=0, wicket_kind="bowled")
    assert e4.status_code == 201
    card = client.get(f"/api/v1/community/matches/{match_id}/scorecard").json()
    assert card["innings"][0]["total_runs"] == 6
    assert card["innings"][0]["total_wickets"] == 1
    assert card["notice"]
    assert card["status"] == "IN_PROGRESS"

    # Correction: Sunil was actually caught, not bowled -> old event voided, audit kept
    event_id = e4.json()["event"]["id"]
    corr = client.post(f"/api/v1/community/matches/{match_id}/events/{event_id}/correct",
                       json={"reason": "Entered wrong dismissal", "wicket_kind": "caught"}, headers=headers)
    assert corr.status_code == 200
    assert corr.json()["corrected_event"]["voided"] is True
    assert corr.json()["new_event"]["wicket_kind"] == "caught"
    assert corr.json()["new_event"]["revision"] == 2
    assert corr.json()["scorecard"]["events_count"] == 4
    # Second correction on the already-voided event is refused
    again = client.post(f"/api/v1/community/matches/{match_id}/events/{event_id}/correct",
                        json={"reason": "again", "wicket_kind": "lbw"}, headers=headers)
    assert again.status_code == 409

    # Remaining legal balls up to the 2-over limit (12 legal balls: 3 bowled, 3 wides/no-balls excluded, 9 left)
    for i in range(6):
        assert ev(f"ev-5-{i}", batter="Manoj", non_striker="Ravi", batter_runs=1).status_code == 201
    for i in range(3):
        assert ev(f"ev-5b-{i}", batter="Manoj", non_striker="Ravi", batter_runs=1).status_code == 201
    # Over limit reached -> conflict
    assert ev("ev-over", batter="Manoj", non_striker="Ravi", batter_runs=1).status_code == 409

    # Innings 2 without innings 1? Already has innings 1; add some
    assert ev("ev-6", innings_number=2, batter="Ajay", bowler="Ravi", non_striker="Vikram", batter_runs=6).status_code == 201

    # Publish and complete
    pub = client.post(f"/api/v1/community/matches/{match_id}/publish", headers=headers)
    assert pub.status_code == 200 and pub.json()["match"]["published"] is True
    comp = client.post(f"/api/v1/community/matches/{match_id}/complete", json={"winner": "Reds", "result_text": "Reds won (community)"}, headers=headers)
    assert comp.status_code == 200 and comp.json()["match"]["status"] == "COMPLETED"
    listed = client.get("/api/v1/community/matches").json()
    assert any(m["id"] == match_id for m in listed["items"])

    # Audit history
    audit = client.get(f"/api/v1/community/matches/{match_id}/audit").json()
    actions = [h["action"] for h in audit["history"]]
    assert "corrected" in actions and "added" in actions and "completed" in actions
    corrected = next(h for h in audit["history"] if h["action"] == "corrected")
    assert corrected["reason"] == "Entered wrong dismissal"
    assert corrected["before"]["wicket_kind"] == "bowled" and corrected["after"]["wicket_kind"] == "caught"

    # Abuse report and admin moderation
    rep = client.post(f"/api/v1/community/matches/{match_id}/report", json={"reason": "Wrong result", "reporter": "fan"})
    assert rep.status_code == 201 and rep.json()["reported"] is True
    assert client.post(f"/api/v1/community/matches/{match_id}/moderate?action=hide").status_code == 403
    mod = client.post(f"/api/v1/community/matches/{match_id}/moderate?action=hide", headers={"X-Admin-Token": "test-admin-token"})
    assert mod.status_code == 200 and mod.json()["match"]["published"] is False
