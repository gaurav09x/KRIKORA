"""Scheduled / manual data jobs.

Jobs are idempotent: re-running them never creates duplicates.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import Integer, cast, func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    DataSource,
    Delivery,
    Innings,
    Match,
    SourceFile,
    SourceImportRun,
)
from engine.coverage.auditor import CoverageAuditor
from engine.ingestion.pipeline import IngestionPipeline

# Cricsheet publishes every match in one archive (all formats, genders and competitions).
# Re-import skips files whose checksum is already stored, so this single archive
# replaces the 14 individual archives used in earlier runs.
DEFAULT_ARCHIVES = ["all_json.zip"]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path, timeout: int = 300) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "KRIKORA-data-engine/1.0 (respectful; single archive fetch)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(dest)


def refresh_archives(db: Session, archives: list[str] | None = None, force: bool = False,
                     dry_run: bool = False, verbose: bool = True) -> dict[str, Any]:
    """Download configured archives, detect changes by checksum, import changed archives."""
    settings = get_settings()
    zips_dir = settings.raw_dir / "zips"
    zips_dir.mkdir(parents=True, exist_ok=True)
    archives = archives or DEFAULT_ARCHIVES
    result: dict[str, Any] = {"checked": [], "changed": [], "unchanged": [], "download_errors": []}
    changed_paths: list[Path] = []
    for archive in archives:
        if not archive.endswith(".zip"):
            archive = f"{archive}_json.zip" if not archive.endswith("_json.zip") else archive
        dest = zips_dir / archive
        old_sha = _sha256_file(dest) if dest.exists() else None
        url = f"{settings.cricsheet_base_url}/{archive}"
        result["checked"].append(archive)
        try:
            tmp_dest = dest.with_suffix(".probe") if dest.exists() else dest
            if dry_run:
                # HEAD-like check only: compare remote Content-Length when available.
                req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "KRIKORA-data-engine/1.0"})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    remote_len = int(resp.headers.get("Content-Length") or 0)
                local_len = dest.stat().st_size if dest.exists() else 0
                (result["changed"] if remote_len and remote_len != local_len else result["unchanged"]).append(archive)
                continue
            _download(url, tmp_dest)
            new_sha = _sha256_file(tmp_dest)
            if old_sha == new_sha:
                if tmp_dest != dest:
                    tmp_dest.unlink(missing_ok=True)
                result["unchanged"].append(archive)
            else:
                if tmp_dest != dest:
                    tmp_dest.replace(dest)
                result["changed"].append(archive)
                changed_paths.append(dest)
        except Exception as exc:  # network or HTTP failures are recorded, not hidden
            result["download_errors"].append({"archive": archive, "error": str(exc)})
    if changed_paths and not dry_run:
        pipeline = IngestionPipeline(db, dry_run=False, run_type="INCREMENTAL", verbose=verbose)
        result["import"] = pipeline.run_paths(changed_paths)
    result["checked_at"] = datetime.now(timezone.utc).isoformat()
    return result


def run_coverage_audit(db: Session) -> dict[str, Any]:
    settings = get_settings()
    auditor = CoverageAuditor(db, settings.manifests_dir, settings.reports_dir)
    return auditor.run()


def run_integrity_audit(db: Session) -> dict[str, Any]:
    """Monthly full integrity audit of stored records."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    issues: dict[str, Any] = {}

    dup = db.query(Match.source_id, Match.source_match_id, func.count(Match.id)).group_by(
        Match.source_id, Match.source_match_id).having(func.count(Match.id) > 1).all()
    issues["duplicate_match_source_ids"] = len(dup)

    # Delivery totals vs innings totals
    delivery_sums = dict(
        db.query(Delivery.innings_id, func.coalesce(func.sum(Delivery.total_runs), 0)).group_by(Delivery.innings_id).all()
    )
    legal_sums = dict(
        db.query(Delivery.innings_id, func.coalesce(func.sum(cast(Delivery.is_legal, Integer)), 0)).group_by(Delivery.innings_id).all()
    )
    run_mismatch, ball_mismatch, empty_innings = [], [], []
    bbb_match_ids = {mid for (mid,) in db.query(Match.id).filter(Match.has_ball_by_ball.is_(True))}
    for inn in db.query(Innings).all():
        if inn.match_id not in bbb_match_ids:
            # Scorecard-only historical innings have no deliveries by design.
            continue
        expected = delivery_sums.get(inn.id, 0)
        if inn.innings_number == 1 or True:
            expected += (inn.penalty_runs_pre or 0) + (inn.penalty_runs_post or 0)
        if expected != inn.total_runs and not inn.forfeited:
            run_mismatch.append({"innings_id": inn.id, "match_id": inn.match_id, "stored": inn.total_runs, "from_deliveries": expected})
        if legal_sums.get(inn.id, 0) != inn.legal_balls and not inn.forfeited:
            ball_mismatch.append({"innings_id": inn.id, "stored": inn.legal_balls, "from_deliveries": legal_sums.get(inn.id, 0)})
        if inn.id not in delivery_sums and not inn.forfeited and not inn.is_super_over:
            empty_innings.append(inn.id)
    issues["innings_total_mismatches"] = run_mismatch[:50]
    issues["innings_total_mismatch_count"] = len(run_mismatch)
    issues["innings_ball_mismatches"] = ball_mismatch[:50]
    issues["innings_ball_mismatch_count"] = len(ball_mismatch)
    issues["innings_without_deliveries"] = empty_innings[:50]

    # Result consistency
    bad_winners = []
    for m in db.query(Match.id, Match.winner_team_id, Match.team1_id, Match.team2_id).filter(Match.winner_team_id.isnot(None)):
        if m.winner_team_id not in (m.team1_id, m.team2_id):
            bad_winners.append(m.id)
    issues["winner_not_in_match"] = bad_winners[:50]
    issues["matches_without_result"] = db.query(func.count(Match.id)).filter(Match.outcome_result == "unknown").scalar()

    # Source files integrity
    imported_files = db.query(func.count(SourceFile.id)).filter(SourceFile.status == "IMPORTED").scalar()
    issues["source_files_imported"] = imported_files
    failed_runs = db.query(func.count(SourceImportRun.id)).filter(SourceImportRun.status == "FAILED").scalar()
    issues["failed_import_runs"] = failed_runs

    report = {
        "audited_at": now.isoformat(),
        "database": str(db.get_bind().url).split("@")[-1],
        "issues": issues,
        "healthy": (
            issues["duplicate_match_source_ids"] == 0
            and issues["innings_total_mismatch_count"] == 0
            and issues["innings_ball_mismatch_count"] == 0
            and not issues["winner_not_in_match"]
        ),
    }
    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    (settings.reports_dir / "integrity_audit.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return report


def run_job(db: Session, name: str, verbose: bool = True) -> dict[str, Any]:
    db.query(DataSource).filter(DataSource.slug == "cricsheet").one_or_none()  # ensure registry seeded
    if name == "daily_incremental":
        out = refresh_archives(db, verbose=verbose)
        out["coverage"] = run_coverage_audit(db)
        return out
    if name == "weekly_gap_audit":
        return run_coverage_audit(db)
    if name == "monthly_integrity_audit":
        coverage = run_coverage_audit(db)
        integrity = run_integrity_audit(db)
        return {"coverage": coverage, "integrity": integrity}
    if name == "full_rescan":
        out = refresh_archives(db, force=True, verbose=verbose)
        out["coverage"] = run_coverage_audit(db)
        return out
    if name == "retry_failed":
        failed = db.query(SourceFile).filter(SourceFile.status == "FAILED").all()
        return {"failed_source_files": len(failed), "note": "Re-run import on the affected archives; already-imported files are skipped by checksum."}
    raise ValueError(f"unknown job: {name}")
