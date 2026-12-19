"""Cricsheet Register ingestion tests (isolated DB, synthetic CSV files)."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models import (
    Base,
    DataSource,
    Player,
    PlayerAlias,
    SourceFile,
    SourceImportRun,
    Venue,
)
from engine.ingestion.register import RegisterIngestor
from engine.sources.registry import seed_sources

PEOPLE = (
    "identifier,name,unique_name,key_cricinfo,key_cricbuzz\n"
    "a0000001,Aarav,Aarav Kumar,12345,\n"
    "zzzzzzzz,Not In Matches,Not In Matches,999,\n"
)
NAMES = (
    "identifier,name\n"
    "a0000001,Aarav Kumar\n"
    "a0000001,A. Kumar\n"
    "zzzzzzzz,Other Person\n"
)
VENUES = (
    "identifier,name,unique_name,key_cricinfo\n"
    "v0000001,Synthetic Oval,Synthetic Oval,555\n"
    "vzzzzzzz,Unused Ground,Unused Ground,777\n"
)
VENUE_NAMES = (
    "identifier,name\n"
    "v0000001,The Synthetic Oval\n"
)


@pytest.fixture()
def iso(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'iso.db').as_posix()}", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    db = Session()
    seed_sources(db)
    db.add(Player(
        cricsheet_id="a0000001", name="Aarav", normalized_name="aarav", unique_name="",
        identifier_sources={"cricsheet": "a0000001"}, data_sources=["cricsheet"],
    ))
    db.add(Venue(
        name="Synthetic Oval", normalized_name="synthetic oval",
        identifier_sources={"cricsheet": "v0000001"},
    ))
    db.commit()
    reg = tmp_path / "register"
    reg.mkdir()
    (reg / "people.csv").write_text(PEOPLE, encoding="utf-8")
    (reg / "names.csv").write_text(NAMES, encoding="utf-8")
    (reg / "venues.csv").write_text(VENUES, encoding="utf-8")
    (reg / "venue_names.csv").write_text(VENUE_NAMES, encoding="utf-8")
    yield db, reg
    db.close()


def test_register_enriches_matched_entities_only(iso):
    db, reg = iso
    stats = RegisterIngestor(db, register_dir=reg).run()

    assert stats["players_matched"] == 1
    assert stats["people_unmatched"] == 1
    assert stats["venues_matched"] == 1
    assert stats["venues_unmatched"] == 1
    assert stats["aliases_added"] == 2  # register name + two name variations minus existing name

    # No new player or venue is created from register rows alone
    assert db.query(Player).count() == 1
    assert db.query(Venue).count() == 1

    player = db.query(Player).filter(Player.cricsheet_id == "a0000001").one()
    assert player.identifier_sources["key_cricinfo"] == "12345"
    assert player.unique_name == "Aarav Kumar"
    assert "cricsheet_register" in player.data_sources
    aliases = {a.normalized_alias for a in db.query(PlayerAlias).filter(PlayerAlias.player_id == player.id)}
    assert {"aarav kumar", "a kumar"} <= aliases

    venue = db.query(Venue).one()
    assert venue.identifier_sources["key_cricinfo"] == "555"

    run = db.query(SourceImportRun).filter(SourceImportRun.run_type == "REGISTER").one()
    assert run.status == "COMPLETED"
    assert run.files_processed == 4
    assert db.query(SourceFile).count() == 4
    source = db.query(DataSource).filter(DataSource.slug == "cricsheet_register").one()
    assert source.status == "APPROVED"
    assert source.last_successful_import_at is not None


def test_register_ingestion_is_idempotent(iso):
    db, reg = iso
    RegisterIngestor(db, register_dir=reg).run()
    aliases_after_first = db.query(PlayerAlias).count()
    files_after_first = db.query(SourceFile).count()
    stats2 = RegisterIngestor(db, register_dir=reg).run()
    assert stats2["aliases_added"] == 0
    assert db.query(PlayerAlias).count() == aliases_after_first
    assert db.query(SourceFile).count() == files_after_first
    assert db.query(Player).count() == 1


def test_register_dry_run_changes_nothing(iso):
    db, reg = iso
    stats = RegisterIngestor(db, dry_run=True, register_dir=reg).run()
    assert stats["dry_run"] is True
    assert stats["players_matched"] == 1
    assert db.query(PlayerAlias).count() == 0
    assert db.query(SourceFile).count() == 0
    assert db.query(SourceImportRun).count() == 0
    player = db.query(Player).one()
    assert "key_cricinfo" not in (player.identifier_sources or {})
