"""Ingestion pipeline, idempotency, provenance and coverage tests (isolated DB)."""
import json
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker

from conftest import fixture_bytes
from app.models import (
    Base,
    BattingInnings,
    BowlingInnings,
    CoverageGap,
    CoverageSnapshot,
    DataSource,
    Delivery,
    Innings,
    Match,
    Partnership,
    Player,
    PlayerAlias,
    SourceFile,
    SourceImportRun,
    SourceLicense,
    Team,
    Venue,
    Wicket,
)
from engine.coverage.auditor import CoverageAuditor
from engine.ingestion.pipeline import IngestionPipeline
from engine.sources.registry import seed_sources


@pytest.fixture()
def iso(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'iso.db').as_posix()}", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    db = Session()
    seed_sources(db)
    db.commit()
    yield db, tmp_path
    db.close()


def _make_zip(tmp_path: Path, extra_readme: str = "", edit_001: bool = False) -> Path:
    raw = json.loads(fixture_bytes("cricsheet_synthetic_t20_001.json"))
    if edit_001:
        raw["info"]["outcome"] = {"by": {"wickets": 9}, "winner": "Beta XI"}  # changed content -> new checksum
    zip_path = tmp_path / "archive.zip"
    readme = (
        "Synthetic archive\n\n"
        "2026-01-10 - club - Synthetic T20 Cup - male - 001 - Alpha XI vs Beta XI\n"
        "2026-02-01 - club - Synthetic T20 Cup - male - 002 - Gamma XI vs Alpha XI\n"
        + extra_readme
    )
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("001.json", json.dumps(raw))
        zf.writestr("002.json", fixture_bytes("cricsheet_synthetic_t20_002.json"))
        zf.writestr("README.txt", readme)
    return zip_path


def test_seed_sources_and_licence_review(iso):
    db, _ = iso
    cricsheet = db.query(DataSource).filter(DataSource.slug == "cricsheet").one()
    assert cricsheet.status == "APPROVED"
    assert "ODC-By" in cricsheet.license_name or "Open Data Commons" in cricsheet.license_name
    assert cricsheet.attribution_text
    assert db.query(DataSource).filter(DataSource.slug == "espn_scoreboard").one().status == "REJECTED"
    assert db.query(DataSource).filter(DataSource.slug == "opencricket_api").one().status == "RESTRICTED"
    assert db.query(DataSource).filter(DataSource.slug == "cricketdatabase").one().status == "REVIEW_REQUIRED"
    assert db.query(SourceLicense).count() >= 6


def test_unapproved_source_cannot_be_ingested(iso):
    db, _ = iso
    with pytest.raises(RuntimeError):
        IngestionPipeline(db, source_slug="opencricket_api")


def test_import_provenance_and_idempotency(iso):
    db, tmp_path = iso
    zip_path = _make_zip(tmp_path)
    manifest_dir = tmp_path / "manifests"
    p1 = IngestionPipeline(db, verbose=False, manifest_dir=manifest_dir)
    stats1 = p1.run_paths([zip_path])
    assert stats1["matches_inserted"] == 2
    assert stats1["matches_rejected"] == 0
    assert stats1["files_processed"] == 2
    assert db.query(Match).count() == 2
    assert db.query(Innings).count() == 4
    assert db.query(Delivery).count() == 49
    assert db.query(Wicket).count() == 5
    assert db.query(Player).count() == 12
    assert db.query(Team).count() == 3
    assert db.query(Venue).count() == 1
    assert db.query(SourceFile).count() == 2
    run = db.query(SourceImportRun).one()
    assert run.status == "COMPLETED"
    assert run.matches_inserted == 2

    # Provenance on every match
    for m in db.query(Match).all():
        assert m.source_id
        assert m.source_match_id
        assert m.checksum and len(m.checksum) == 64
        assert m.source_url and "cricsheet" in m.source_url
        assert m.license_ref == "ODC-By 1.0"
        assert m.imported_at is not None
        assert m.verification_status == "SOURCE_VERIFIED"

    # Batting/bowling/partnership rows exist
    assert db.query(BattingInnings).count() > 0
    assert db.query(BowlingInnings).count() > 0
    assert db.query(Partnership).count() > 0

    # Manifest written from README
    manifest = json.loads((manifest_dir / "archive.json").read_text())
    assert manifest["total"] == 2

    # Re-run the same archive: nothing duplicated, no new run errors
    p2 = IngestionPipeline(db, verbose=False, manifest_dir=manifest_dir)
    stats2 = p2.run_paths([zip_path])
    assert stats2["matches_inserted"] == 0
    assert stats2["matches_updated"] == 0
    assert stats2["matches_skipped"] == 2
    assert db.query(Match).count() == 2
    assert db.query(Delivery).count() == 49
    assert db.query(Player).count() == 12
    assert db.query(Innings).count() == 4
    assert db.query(Wicket).count() == 5


def test_changed_match_file_updates_in_place(iso):
    db, tmp_path = iso
    zip1 = _make_zip(tmp_path / "a") if False else None
    tmp1 = tmp_path / "run1"
    tmp2 = tmp_path / "run2"
    tmp1.mkdir()
    tmp2.mkdir()
    zip_path = _make_zip(tmp1)
    IngestionPipeline(db, verbose=False, manifest_dir=tmp_path / "manifests").run_paths([zip_path])
    old_ids = {m.source_match_id: m.id for m in db.query(Match).all()}

    zip2 = _make_zip(tmp2, edit_001=True)
    stats = IngestionPipeline(db, verbose=False, manifest_dir=tmp_path / "manifests").run_paths([zip2])
    assert stats["matches_updated"] == 1
    assert stats["matches_inserted"] == 0
    assert stats["matches_skipped"] == 1
    assert db.query(Match).count() == 2
    assert db.query(Delivery).count() == 49
    m1 = db.query(Match).filter(Match.source_match_id == "001").one()
    assert m1.id != old_ids["001"]
    assert m1.outcome_by_wickets == 9
    assert db.query(Innings).filter(Innings.match_id == m1.id).count() == 2


def test_dry_run_changes_nothing(iso):
    db, tmp_path = iso
    zip_path = _make_zip(tmp_path)
    pipeline = IngestionPipeline(db, dry_run=True, verbose=False, manifest_dir=tmp_path / "manifests")
    stats = pipeline.run_paths([zip_path])
    assert stats["matches_inserted"] == 2
    assert stats["deliveries_inserted"] == 49
    assert db.query(Match).count() == 0
    assert db.query(Delivery).count() == 0
    assert db.query(SourceImportRun).count() == 0
    assert db.query(Player).count() == 0


def test_rejected_match_does_not_block_run(iso):
    db, tmp_path = iso
    bad = json.loads(fixture_bytes("cricsheet_synthetic_t20_001.json"))
    bad["info"]["teams"] = ["Alpha XI"]
    good = fixture_bytes("cricsheet_synthetic_t20_002.json")
    zip_path = tmp_path / "mixed.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("bad.json", json.dumps(bad))
        zf.writestr("002.json", good)
    stats = IngestionPipeline(db, verbose=False, manifest_dir=tmp_path / "manifests").run_paths([zip_path])
    assert stats["matches_inserted"] == 1
    assert stats["matches_rejected"] == 1
    assert db.query(Match).count() == 1


def test_identity_resolution_does_not_merge_different_ids(iso):
    db, tmp_path = iso
    zip_path = _make_zip(tmp_path)
    IngestionPipeline(db, verbose=False, manifest_dir=tmp_path / "manifests").run_paths([zip_path])
    # Two different people with the same display name must stay separate.
    raw = json.loads(fixture_bytes("cricsheet_synthetic_t20_002.json"))
    raw["info"]["registry"]["people"]["Aarav"] = "z9999999"  # same name, different Cricsheet id
    alt = tmp_path / "alt"
    alt.mkdir()
    alt_zip = alt / "alt.zip"
    with zipfile.ZipFile(alt_zip, "w") as zf:
        zf.writestr("003.json", json.dumps(raw))
    IngestionPipeline(db, verbose=False, manifest_dir=tmp_path / "manifests2").run_paths([alt_zip])
    aaravs = db.query(Player).filter(Player.name == "Aarav").all()
    assert len(aaravs) == 2
    assert {p.cricsheet_id for p in aaravs} == {"a0000001", "z9999999"}
    assert db.query(Match).count() == 3


def test_identity_alias_recorded_for_same_id_with_new_name(iso):
    db, tmp_path = iso
    IngestionPipeline(db, verbose=False, manifest_dir=tmp_path / "manifests").run_paths([_make_zip(tmp_path)])
    # Same Cricsheet id but a fuller display name in another file -> alias, not a new player
    raw = json.loads(fixture_bytes("cricsheet_synthetic_t20_002.json"))
    raw["info"]["registry"]["people"]["Aarav Kumar"] = raw["info"]["registry"]["people"].pop("Aarav")
    for inn in raw["innings"]:
        for ov in inn["overs"]:
            for dd in ov["deliveries"]:
                for key in ("batter", "non_striker", "bowler"):
                    if dd[key] == "Aarav":
                        dd[key] = "Aarav Kumar"
    alt = tmp_path / "alt2"
    alt.mkdir()
    alt_zip = alt / "alt.zip"
    with zipfile.ZipFile(alt_zip, "w") as zf:
        zf.writestr("003.json", json.dumps(raw))
    IngestionPipeline(db, verbose=False, manifest_dir=tmp_path / "manifests2").run_paths([alt_zip])
    aaravs = db.query(Player).filter(Player.cricsheet_id == "a0000001").all()
    assert len(aaravs) == 1
    aliases = {a.normalized_alias for a in db.query(PlayerAlias).filter(PlayerAlias.player_id == aaravs[0].id).all()}
    assert "aarav kumar" in aliases
    assert "aarav" in aliases


def test_coverage_auditor_reports_actual_coverage(iso):
    db, tmp_path = iso
    manifest_dir = tmp_path / "manifests"
    report_dir = tmp_path / "reports"
    zip_path = _make_zip(tmp_path, extra_readme="2026-03-01 - club - Synthetic T20 Cup - male - 009 - Alpha XI vs Gamma XI\n")
    IngestionPipeline(db, verbose=False, manifest_dir=manifest_dir).run_paths([zip_path])
    auditor = CoverageAuditor(db, manifest_dir, report_dir)
    summary = auditor.run()
    overall = summary["overall"]
    assert overall["total_matches"] == 2
    assert overall["earliest_match_date"] == "2026-01-10"
    assert overall["latest_match_date"] == "2026-02-01"
    assert overall["coverage_status"] == "GAPS_IDENTIFIED"  # catalogue lists 3 matches, only 2 stored
    assert summary["gaps_by_type"].get("CATALOGUE_MISSING") == 1
    # Missing match number 2? Match numbers 1 (001) and 2 (002) exist in season 2026 -> no number hole
    assert summary["gaps_by_type"].get("MISSING_MATCH_NUMBER") is None
    # Reports written
    assert (report_dir / "coverage_summary.json").exists()
    assert (report_dir / "coverage_by_competition.csv").exists()
    assert (report_dir / "coverage_gaps.csv").exists()
    csv_text = (report_dir / "coverage_by_competition.csv").read_text()
    assert "Synthetic T20 Cup" in csv_text
    # Country coverage is honestly NOT_AVAILABLE
    country = next(c for c in summary["countries"] if c["scope_type"] == "COUNTRY")
    assert country["coverage_status"] == "NOT_AVAILABLE"
    # Format snapshot
    fmt = next(f for f in summary["formats"] if f["scope_key"] == "T20")
    assert fmt["total_matches"] == 2
    assert fmt["matches_with_ball_by_ball"] == 2
    # Re-running audit is idempotent (latest snapshots and gaps replaced, not duplicated)
    CoverageAuditor(db, manifest_dir, report_dir).run()
    assert db.query(CoverageSnapshot).filter(CoverageSnapshot.snapshot_group == "latest").count() == len(auditor.snapshots)
    assert db.query(CoverageGap).count() == 1


def test_coverage_status_complete_when_catalogue_matches(iso):
    db, tmp_path = iso
    manifest_dir = tmp_path / "manifests"
    report_dir = tmp_path / "reports"
    zip_path = _make_zip(tmp_path)
    IngestionPipeline(db, verbose=False, manifest_dir=manifest_dir).run_paths([zip_path])
    summary = CoverageAuditor(db, manifest_dir, report_dir).run()
    assert summary["gaps_by_type"].get("CATALOGUE_MISSING") is None
    assert summary["overall"]["coverage_status"] == "COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE"
    fmt = next(f for f in summary["formats"] if f["scope_key"] == "T20")
    assert fmt["coverage_status"] == "COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE"


def test_coverage_detects_missing_match_numbers(iso):
    db, tmp_path = iso
    raw = json.loads(fixture_bytes("cricsheet_synthetic_t20_002.json"))
    raw["info"]["event"]["match_number"] = 4  # season has numbers 1 (001) and 4 (002) -> holes 2, 3
    manifest_dir = tmp_path / "manifests"
    zip_path = tmp_path / "num.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("001.json", fixture_bytes("cricsheet_synthetic_t20_001.json"))
        zf.writestr("002.json", json.dumps(raw))
    IngestionPipeline(db, verbose=False, manifest_dir=manifest_dir).run_paths([zip_path])
    summary = CoverageAuditor(db, manifest_dir, tmp_path / "reports").run()
    assert summary["gaps_by_type"].get("MISSING_MATCH_NUMBER") == 1
    gap = db.query(CoverageGap).filter(CoverageGap.gap_type == "MISSING_MATCH_NUMBER").one()
    assert gap.details["missing_numbers"] == [2, 3] or gap.details["missing_numbers"] == [3, 2]
    assert gap.missing_count == 2
