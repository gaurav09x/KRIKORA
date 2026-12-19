"""Parser and validation tests using the synthetic fixtures."""
import copy
import json

from conftest import fixture_bytes
from engine.parsers.cricsheet import ParseError, parse_match
from engine.ingestion.pipeline import parse_readme_catalogue
from engine.validation.rules import validate_match


def _raw_001():
    return json.loads(fixture_bytes("cricsheet_synthetic_t20_001.json"))


def test_parse_synthetic_match():
    parsed = parse_match(_raw_001(), "001")
    assert parsed["teams"] == ["Alpha XI", "Beta XI"]
    assert parsed["match_type"] == "T20"
    assert parsed["match_date"].isoformat() == "2026-01-10"
    assert parsed["event_name"] == "Synthetic T20 Cup"
    assert parsed["event_match_number"] == 1
    assert parsed["venue_registry_id"] == "v0000001"
    assert len(parsed["innings"]) == 2
    assert sum(len(i["deliveries"]) for i in parsed["innings"]) == 19 + 9
    first = parsed["innings"][0]["deliveries"]
    assert first[2]["extras"]["wides"] == 1
    assert first[1]["batter_runs"] == 4
    assert first[3]["batter_runs"] == 6
    assert first[6]["extras"]["noballs"] == 1
    assert parsed["people"]["Aarav"] == "a0000001"
    w = [d for d in first if d["wickets"]][0]
    assert w["wickets"][0]["kind"] == "bowled"
    assert w["wickets"][0]["player_out"] == "Biren"


def test_parse_rejects_bad_document():
    raw = _raw_001()
    raw["info"]["teams"] = ["Only One"]
    try:
        parse_match(raw, "bad")
        assert False, "expected ParseError"
    except ParseError:
        pass
    raw = _raw_001()
    del raw["info"]["dates"]
    try:
        parse_match(raw, "bad")
        assert False, "expected ParseError"
    except ParseError:
        pass


def test_validation_clean_for_fixtures():
    for name, mid in (("cricsheet_synthetic_t20_001.json", "001"), ("cricsheet_synthetic_t20_002.json", "002")):
        parsed = parse_match(json.loads(fixture_bytes(name)), mid)
        result = validate_match(parsed)
        assert result["errors"] == [], result
        assert result["warnings"] == [], result


def test_validation_detects_hard_errors():
    parsed = parse_match(_raw_001(), "001")
    bad = copy.deepcopy(parsed)
    bad["innings"][0]["deliveries"][0]["total_runs"] = 5  # does not add up
    assert any("runs do not add up" in e for e in validate_match(bad)["errors"])

    bad = copy.deepcopy(parsed)
    bad["innings"][0]["deliveries"][0]["extras"] = {"wides": 3}
    bad["innings"][0]["deliveries"][0]["extra_runs"] = 1
    bad["innings"][0]["deliveries"][0]["total_runs"] = 1
    assert any("extras breakdown" in e for e in validate_match(bad)["errors"])

    bad = copy.deepcopy(parsed)
    bad["innings"][0]["deliveries"][1], bad["innings"][0]["deliveries"][0] = bad["innings"][0]["deliveries"][0], bad["innings"][0]["deliveries"][1]
    assert any("delivery order broken" in e for e in validate_match(bad)["errors"])

    bad = copy.deepcopy(parsed)
    bad["outcome"]["winner"] = "Unknown XI"
    assert any("not one of the teams" in e for e in validate_match(bad)["errors"])

    bad = copy.deepcopy(parsed)
    # 11 wickets in a regular innings
    for i in range(11):
        bad["innings"][0]["deliveries"].append({
            "over_number": 10 + i // 6, "ball_in_over": i % 6 + 1, "actual_delivery": 1, "batter": "Aarav",
            "non_striker": "Biren", "bowler": "Farid", "batter_runs": 0, "extra_runs": 0, "total_runs": 0,
            "extras": {"wides": 0, "noballs": 0, "byes": 0, "legbyes": 0, "penalty": 0},
            "wickets": [{"player_out": "Dev", "kind": "bowled", "fielder_names": [], "fielder_ids": []}],
        })
    assert any("wickets exceeds 10" in e for e in validate_match(bad)["errors"])


def test_validation_warnings_are_not_errors():
    parsed = parse_match(_raw_001(), "001")
    bad = copy.deepcopy(parsed)
    bad["innings"][0]["deliveries"][0]["wickets"] = [{"player_out": "Aarav", "kind": "obstructing the field", "fielder_names": [], "fielder_ids": []}]
    bad["outcome"]["result"] = "no result"
    result = validate_match(bad)
    assert result["errors"] == []
    assert result["warnings"], "expected warnings for unusual dismissal / outcome combination"


def test_readme_catalogue_parser():
    readme = (
        "This zip contains ...\n\n"
        "2026-01-10 - club - Synthetic T20 Cup - male - 001 - Alpha XI vs Beta XI\n"
        "2026-02-01 - club - Synthetic T20 Cup - male - 002 - Gamma XI vs Alpha XI\n"
        "not a match line\n"
    )
    entries = parse_readme_catalogue(readme)
    assert len(entries) == 2
    assert entries[0] == {"id": "001", "date": "2026-01-10", "team_type": "club", "event": "Synthetic T20 Cup",
                          "gender": "male", "teams": "Alpha XI vs Beta XI"}
