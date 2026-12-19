"""KRIKORA data engine command line.

Usage (from the repository root, after setting PYTHONPATH):
    python -m engine.cli init-db
    python -m engine.cli seed-sources
    python -m engine.cli import --paths data/raw/zips/*.zip [--dry-run] [--limit N]
    python -m engine.cli coverage
    python -m engine.cli job --name daily_incremental
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "backend", ROOT / "data-engine"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from app.core.config import get_settings  # noqa: E402
from app.core.db import SessionLocal, engine  # noqa: E402
from app.models import Base, DataSource  # noqa: E402
from engine.coverage.auditor import CoverageAuditor  # noqa: E402
from engine.enrichment.countries import run_country_enrichment  # noqa: E402
from engine.enrichment.wikidata import run_wikidata_enrichment  # noqa: E402
from engine.ingestion.historical import HistoricalScorecardImporter  # noqa: E402
from engine.ingestion.pipeline import IngestionPipeline  # noqa: E402
from engine.ingestion.register import RegisterIngestor  # noqa: E402
from engine.jobs.runner import refresh_archives, run_integrity_audit, run_job  # noqa: E402
from engine.sources.registry import seed_sources  # noqa: E402


def cmd_init_db(_args) -> None:
    Base.metadata.create_all(engine)
    print(f"schema ready on {engine.url.render_as_string(hide_password=True)}")


def cmd_seed_sources(_args) -> None:
    with SessionLocal() as db:
        n = seed_sources(db)
        db.commit()
    print(f"seeded/refreshed {n} sources")


def cmd_import(args) -> None:
    settings = get_settings()
    paths = [Path(p) for p in args.paths]
    with SessionLocal() as db:
        if db.query(DataSource).filter(DataSource.slug == "cricsheet").one_or_none() is None:
            seed_sources(db)
            db.commit()
        pipeline = IngestionPipeline(db, dry_run=args.dry_run, run_type="FULL" if not args.dry_run else "DRY_RUN",
                                     limit=args.limit)
        stats = pipeline.run_paths(paths)
    print(json.dumps(stats, indent=2, default=str))
    if not args.dry_run:
        settings.reports_dir.mkdir(parents=True, exist_ok=True)
        (settings.reports_dir / f"import_run_{stats.get('run_id') or 'dry'}.json").write_text(
            json.dumps(stats, indent=2, default=str), encoding="utf-8")


def cmd_import_historical(args) -> None:
    settings = get_settings()
    with SessionLocal() as db:
        if db.query(DataSource).filter(DataSource.slug == "historical_scorecards").one_or_none() is None:
            seed_sources(db)
            db.commit()
        importer = HistoricalScorecardImporter(db, dry_run=args.dry_run, limit=args.limit)
        stats = importer.run()
    print(json.dumps(stats, indent=2, default=str))
    if not args.dry_run:
        settings.reports_dir.mkdir(parents=True, exist_ok=True)
        (settings.reports_dir / "import_historical_run.json").write_text(
            json.dumps(stats, indent=2, default=str), encoding="utf-8")


def cmd_register(args) -> None:
    with SessionLocal() as db:
        if db.query(DataSource).filter(DataSource.slug == "cricsheet_register").one_or_none() is None:
            seed_sources(db)
            db.commit()
        ingestor = RegisterIngestor(db, dry_run=args.dry_run)
        stats = ingestor.run(force_download=args.force_download)
    if args.quiet:
        stats.pop("files", None)
    print(json.dumps(stats, indent=2, default=str))


def cmd_enrich_countries(args) -> None:
    settings = get_settings()
    with SessionLocal() as db:
        stats = run_country_enrichment(db, settings.raw_dir, dry_run=args.dry_run)
    print(json.dumps({k: v for k, v in stats.items() if k != 'unresolved_venues'}, indent=2, default=str))
    if stats.get('unresolved_venues'):
        print('unresolved sample:', stats['unresolved_venues'][:20])


def cmd_enrich_wikidata(args) -> None:
    with SessionLocal() as db:
        stats = run_wikidata_enrichment(db, dry_run=args.dry_run, limit=args.limit)
    print(json.dumps(stats, indent=2, default=str))


def cmd_coverage(_args) -> None:
    settings = get_settings()
    with SessionLocal() as db:
        auditor = CoverageAuditor(db, settings.manifests_dir, settings.reports_dir)
        summary = auditor.run()
    overall = summary["overall"]
    print(f"Overall: {overall['total_matches']} matches, {overall['earliest_match_date']} -> {overall['latest_match_date']}, status {overall['coverage_status']}")
    print("By format:")
    for f in summary["formats"]:
        print(f"  {f['scope_key']:<6} {f['total_matches']:>6} matches  {f['earliest_match_date']} -> {f['latest_match_date']}  {f['coverage_status']}  gaps={f['gap_count']}")
    print(f"Gaps: {summary['gap_total']} {summary['gaps_by_type']}")
    print(f"Reports written to {settings.reports_dir}")


def cmd_download(args) -> None:
    settings = get_settings()
    zips = settings.raw_dir / "zips"
    zips.mkdir(parents=True, exist_ok=True)
    import urllib.request
    for name in args.archives:
        archive = name if name.endswith(".zip") else f"{name}_json.zip"
        dest = zips / archive
        url = f"{settings.cricsheet_base_url}/{archive}"
        print(f"downloading {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "KRIKORA-data-engine/1.0"})
        with urllib.request.urlopen(req, timeout=settings.download_timeout_seconds) as resp, dest.open("wb") as out:
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
        print(f"  saved {dest} ({dest.stat().st_size / 1e6:.1f} MB)")


def cmd_job(args) -> None:
    with SessionLocal() as db:
        if db.query(DataSource).filter(DataSource.slug == "cricsheet").one_or_none() is None:
            seed_sources(db)
            db.commit()
        if args.name == "refresh":
            out = refresh_archives(db, archives=args.archives or None, dry_run=args.dry_run)
        elif args.name == "integrity":
            out = run_integrity_audit(db)
        else:
            out = run_job(db, args.name)
    if isinstance(out, dict):
        out.pop("competitions", None)
        print(json.dumps(out, indent=2, default=str)[:6000])


def main() -> None:
    parser = argparse.ArgumentParser(prog="krikora-engine")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db").set_defaults(func=cmd_init_db)
    sub.add_parser("seed-sources").set_defaults(func=cmd_seed_sources)
    p_imp = sub.add_parser("import")
    p_imp.add_argument("--paths", nargs="+", required=True)
    p_imp.add_argument("--dry-run", action="store_true")
    p_imp.add_argument("--limit", type=int, default=None)
    p_imp.set_defaults(func=cmd_import)
    p_hist = sub.add_parser("import-historical")
    p_hist.add_argument("--dry-run", action="store_true")
    p_hist.add_argument("--limit", type=int, default=None)
    p_hist.set_defaults(func=cmd_import_historical)
    p_reg = sub.add_parser("register")
    p_reg.add_argument("--dry-run", action="store_true")
    p_reg.add_argument("--force-download", action="store_true")
    p_reg.add_argument("--quiet", action="store_true")
    p_reg.set_defaults(func=cmd_register)
    p_enr = sub.add_parser("enrich-countries")
    p_enr.add_argument("--dry-run", action="store_true")
    p_enr.set_defaults(func=cmd_enrich_countries)
    p_wd = sub.add_parser("enrich-wikidata")
    p_wd.add_argument("--dry-run", action="store_true")
    p_wd.add_argument("--limit", type=int, default=None)
    p_wd.set_defaults(func=cmd_enrich_wikidata)
    sub.add_parser("coverage").set_defaults(func=cmd_coverage)
    p_dl = sub.add_parser("download")
    p_dl.add_argument("--archives", nargs="+", required=True)
    p_dl.set_defaults(func=cmd_download)
    p_job = sub.add_parser("job")
    p_job.add_argument("--name", required=True, choices=["refresh", "daily_incremental", "weekly_gap_audit", "monthly_integrity_audit", "full_rescan", "retry_failed", "integrity"])
    p_job.add_argument("--archives", nargs="*", default=None)
    p_job.add_argument("--dry-run", action="store_true")
    p_job.set_defaults(func=cmd_job)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
