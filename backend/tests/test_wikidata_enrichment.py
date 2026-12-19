"""Wikidata player enrichment tests (no network: fetchers are stubbed)."""
from datetime import date

from sqlalchemy.orm import Session


def _seed_player(db: Session, name: str, cricinfo: str | None, **fields):
    from app.models import Player, PlayerAlias

    p = Player(
        cricsheet_id=f"test-{name}", name=name, normalized_name=name.lower(), unique_name=name,
        identifier_sources={"cricsheet": f"test-{name}", **({"key_cricinfo": cricinfo} if cricinfo else {})},
        data_sources=["cricsheet"], **fields,
    )
    db.add(p)
    db.flush()
    db.add(PlayerAlias(player_id=p.id, alias=name, normalized_alias=name.lower(), source="cricsheet"))
    db.commit()
    return p


def _stub_batch(ids):
    data = {}
    for cid in ids:
        if cid == "111":
            data[cid] = {
                "qid": "Q1", "label": "Virat Kohli", "dob": date(1988, 11, 5), "country": "India",
                "photo_url": "https://commons.wikimedia.org/wiki/Special:FilePath/Virat%20Kohli.jpg?width=400",
                "photo_title": "File:Virat Kohli.jpg",
            }
        elif cid == "222":
            # Item exists but has no date of birth and no photo
            data[cid] = {"qid": "Q2", "label": "Test Player", "dob": None, "country": None,
                         "photo_url": None, "photo_title": None}
        elif cid == "444":
            data[cid] = {"qid": "Q4", "label": "Existing Country", "dob": None, "country": "India",
                         "photo_url": None, "photo_title": None}
    return data


def _stub_credits(titles):
    return {"File:Virat Kohli.jpg": "Photo: Wikimedia Commons · Example Author · CC BY-SA 4.0"}


def test_wikidata_enrichment_fills_only_existing_values(seeded_engine):
    from app.models import Player
    from engine.enrichment.wikidata import run_wikidata_enrichment

    db = Session(seeded_engine)
    try:
        a = _seed_player(db, "V Kohli", "111")
        b = _seed_player(db, "Test Player", "222")
        c = _seed_player(db, "No Item", "333")
        d = _seed_player(db, "No Cricinfo Key", None)
        # Existing value must not be overwritten
        e = _seed_player(db, "Existing Country", "444", country="Kenya")

        stats = run_wikidata_enrichment(db, batch_fetcher=_stub_batch, credit_fetcher=_stub_credits, verbose=False)
        assert stats["matched_items"] == 3  # a, b, e
        assert stats["dob_filled"] == 1
        assert stats["full_name_filled"] == 3  # a, b and e (label from Wikidata)
        assert stats["photo_filled"] == 1

        db.expire_all()
        pa = db.get(Player, a.id)
        assert pa.country == "India"
        assert pa.date_of_birth == date(1988, 11, 5)
        assert pa.full_name == "Virat Kohli"
        assert pa.photo_url.startswith("https://commons.wikimedia.org/")
        assert "Example Author" in pa.photo_credit and "CC BY-SA 4.0" in pa.photo_credit
        assert pa.identifier_sources["wikidata"] == "Q1"
        assert "wikidata" in pa.data_sources

        pb = db.get(Player, b.id)
        assert pb.full_name == "Test Player"
        assert pb.country is None and pb.date_of_birth is None and pb.photo_url is None

        pc = db.get(Player, c.id)
        assert pc.country is None and pc.date_of_birth is None and pc.full_name is None
        assert "wikidata" not in (pc.data_sources or [])

        pe = db.get(Player, e.id)
        assert pe.country == "Kenya"  # not overwritten

        pd = db.get(Player, d.id)
        assert pd.country is None

        # Idempotent second run: nothing new is filled or overwritten
        stats2 = run_wikidata_enrichment(db, batch_fetcher=_stub_batch, credit_fetcher=_stub_credits, verbose=False)
        assert stats2["dob_filled"] == 0 and stats2["photo_filled"] == 0
        assert stats2["country_filled"] == 0
    finally:
        db.close()


def test_wikidata_enrichment_dry_run_and_limit(seeded_engine):
    from app.models import Player
    from engine.enrichment.wikidata import run_wikidata_enrichment

    db = Session(seeded_engine)
    try:
        before = db.query(Player).filter(Player.country.isnot(None)).count()
        stats = run_wikidata_enrichment(db, dry_run=True, limit=1,
                                        batch_fetcher=_stub_batch, credit_fetcher=_stub_credits, verbose=False)
        assert stats["dry_run"] is True
        assert stats["players_checked"] == 1
        assert db.query(Player).filter(Player.country.isnot(None)).count() == before

        stats = run_wikidata_enrichment(db, batch_fetcher=_stub_batch, credit_fetcher=_stub_credits, verbose=False)
        assert stats["run_id"] is not None
        assert stats["errors"] == 0
    finally:
        db.close()
