"""Test configuration. Uses an isolated temporary SQLite database and synthetic
fixtures clearly labelled as synthetic."""
import os
import pathlib
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "data-engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

_TMP = pathlib.Path(tempfile.mkdtemp(prefix="krikora_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["DATA_DIR"] = str(_TMP / "data")
os.environ["CACHE_TTL_SECONDS"] = "0"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["ADMIN_TOKEN"] = "test-admin-token"
os.environ["ENVIRONMENT"] = "test"
# Tests must not call a real live provider even when the developer's .env has a key.
os.environ["LIVE_PROVIDER"] = "disabled"
os.environ["SPORTMONKS_API_KEY"] = ""
os.environ["CRICKETDATA_API_KEY"] = ""

FIXTURES_DIR = pathlib.Path(__file__).resolve().parent / "fixtures"

import pytest  # noqa: E402

from app.core.db import SessionLocal, engine  # noqa: E402
from app.core.security import rate_limiter  # noqa: E402
from app.models import Base  # noqa: E402


def fixture_bytes(name: str) -> bytes:
    return (FIXTURES_DIR / name).read_bytes()


@pytest.fixture(scope="session")
def seeded_engine():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    from engine.sources.registry import seed_sources

    db = SessionLocal()
    seed_sources(db)
    db.commit()
    db.close()

    archive = _TMP / "synthetic_t20_json.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("001.json", fixture_bytes("cricsheet_synthetic_t20_001.json"))
        zf.writestr("002.json", fixture_bytes("cricsheet_synthetic_t20_002.json"))
        zf.writestr(
            "README.txt",
            "Synthetic test archive.\n\n"
            "2026-01-10 - club - Synthetic T20 Cup - male - 001 - Alpha XI vs Beta XI\n"
            "2026-02-01 - club - Synthetic T20 Cup - male - 002 - Gamma XI vs Alpha XI\n",
        )
    from engine.ingestion.pipeline import IngestionPipeline

    db = SessionLocal()
    pipeline = IngestionPipeline(db, dry_run=False, run_type="FULL", verbose=False, manifest_dir=_TMP / "data" / "manifests")
    stats = pipeline.run_paths([archive])
    db.commit()
    assert stats["matches_inserted"] == 2, stats
    from engine.coverage.auditor import CoverageAuditor

    CoverageAuditor(db, _TMP / "data" / "manifests", _TMP / "data" / "reports").run()
    db.close()
    return engine


@pytest.fixture()
def db(seeded_engine):
    rate_limiter.reset()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db):
    from fastapi.testclient import TestClient

    from app.core.db import get_db
    from app.main import app

    def override_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def tmp_data_dir():
    return _TMP / "data"
