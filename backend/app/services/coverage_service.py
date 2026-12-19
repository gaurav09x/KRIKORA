"""Coverage, freshness and data-source read services."""
from __future__ import annotations

import csv
import io
import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import CoverageGap, CoverageSnapshot, DataSource, SourceLicense, SourceImportRun, SourceFile

FRIENDLY_STATUS = {
    "COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE": "Verified against available catalogue",
    "PARTIAL": "Partial",
    "GAPS_IDENTIFIED": "Gaps identified",
    "NOT_AVAILABLE": "Not available",
    "NOT_VERIFIED": "Not verified",
    "RESTRICTED_BY_LICENSE": "Restricted by licence",
}


def snap_to_dict(s: CoverageSnapshot) -> dict[str, Any]:
    return {
        "scope_type": s.scope_type, "scope_key": s.scope_key, "scope_label": s.scope_label,
        "coverage_status": s.coverage_status, "coverage_label": FRIENDLY_STATUS.get(s.coverage_status, s.coverage_status),
        "earliest_match_date": s.earliest_match_date.isoformat() if s.earliest_match_date else None,
        "latest_match_date": s.latest_match_date.isoformat() if s.latest_match_date else None,
        "total_matches": s.total_matches, "matches_with_scorecard": s.matches_with_scorecard,
        "matches_with_ball_by_ball": s.matches_with_ball_by_ball, "matches_partial": s.matches_partial,
        "matches_verified": s.matches_verified, "new_matches_recent": s.new_matches_recent,
        "gap_count": s.gap_count, "source_slug": s.source_slug,
        "last_sync_at": s.last_sync_at.isoformat() if s.last_sync_at else None,
        "last_audit_at": s.last_audit_at.isoformat() if s.last_audit_at else None,
        "details": s.details or {},
    }


def latest_snapshots(db: Session, scope_type: str | None = None) -> list[dict[str, Any]]:
    q = db.query(CoverageSnapshot).filter(CoverageSnapshot.snapshot_group == "latest")
    if scope_type:
        q = q.filter(CoverageSnapshot.scope_type == scope_type.upper())
    rows = q.order_by(CoverageSnapshot.scope_type, CoverageSnapshot.total_matches.desc()).all()
    return [snap_to_dict(s) for s in rows]


def coverage_overview(db: Session) -> dict[str, Any]:
    snaps = latest_snapshots(db)
    by_type: dict[str, list[dict[str, Any]]] = {}
    for s in snaps:
        by_type.setdefault(s["scope_type"], []).append(s)
    overall = next((s for s in by_type.get("OVERALL", [])), None)
    gaps_total = db.query(CoverageGap).count()
    gaps_by_type = dict(db.query(CoverageGap.gap_type, __import__("sqlalchemy").func.count(CoverageGap.id)).group_by(CoverageGap.gap_type).all())
    pending_sources = db.query(DataSource).filter(DataSource.status.in_(["REVIEW_REQUIRED", "RESTRICTED"])).all()
    return {
        "generated_from": "latest coverage audit",
        "overall": overall,
        "last_audit_at": overall["last_audit_at"] if overall else None,
        "by_status": {st: sum(1 for s in snaps if s["coverage_status"] == st) for st in FRIENDLY_STATUS},
        "formats": by_type.get("FORMAT", []),
        "genders": by_type.get("GENDER", []),
        "sources": by_type.get("SOURCE", []),
        "countries": by_type.get("COUNTRY", []),
        "competitions": by_type.get("COMPETITION", []),
        "seasons_sample": by_type.get("SEASON", [])[:50],
        "gaps_total": gaps_total,
        "gaps_by_type": gaps_by_type,
        "sources_awaiting_review": [{"slug": s.slug, "name": s.name, "status": s.status} for s in pending_sources],
        "disclaimer": "Coverage is calculated from stored records and imported source catalogues. A latest match date does not prove every match through that date is present.",
    }


def freshness(db: Session, format: str | None = None, competition_id: int | None = None, gender: str | None = None) -> dict[str, Any]:
    snaps = db.query(CoverageSnapshot).filter(CoverageSnapshot.snapshot_group == "latest")
    snap = None
    scope = "overall"
    if competition_id is not None:
        snap = snaps.filter(CoverageSnapshot.scope_type == "COMPETITION", CoverageSnapshot.scope_key == str(competition_id)).first()
        scope = f"competition:{competition_id}"
    elif format:
        snap = snaps.filter(CoverageSnapshot.scope_type == "FORMAT", CoverageSnapshot.scope_key == format.upper()).first()
        scope = f"format:{format}"
    elif gender:
        snap = snaps.filter(CoverageSnapshot.scope_type == "GENDER", CoverageSnapshot.scope_key == gender).first()
        scope = f"gender:{gender}"
    if snap is None:
        snap = snaps.filter(CoverageSnapshot.scope_type == "OVERALL").first()
    if snap is None:
        return {"scope": scope, "latest_match_date": None, "coverage_status": "NOT_VERIFIED",
                "label": "Data coverage not verified yet", "last_audit_at": None}
    latest = snap.latest_match_date.strftime("%d %B %Y") if snap.latest_match_date else None
    label = f"Historical data verified through: {latest}" if latest else "Historical data coverage not available"
    return {
        "scope": scope, "scope_label": snap.scope_label, "latest_match_date": snap.latest_match_date.isoformat() if snap.latest_match_date else None,
        "earliest_match_date": snap.earliest_match_date.isoformat() if snap.earliest_match_date else None,
        "total_matches": snap.total_matches, "coverage_status": snap.coverage_status,
        "coverage_label": FRIENDLY_STATUS.get(snap.coverage_status, snap.coverage_status),
        "label": label, "last_audit_at": snap.last_audit_at.isoformat() if snap.last_audit_at else None,
        "last_sync_at": snap.last_sync_at.isoformat() if snap.last_sync_at else None,
        "note": "Calculated from stored matches. Not a guarantee that every match up to this date is present.",
    }


def list_gaps(db: Session, gap_type: str | None = None, competition_id: int | None = None, limit: int = 100) -> dict[str, Any]:
    q = db.query(CoverageGap)
    if gap_type:
        q = q.filter(CoverageGap.gap_type == gap_type.upper())
    if competition_id is not None:
        q = q.filter(CoverageGap.competition_id == competition_id)
    total = q.count()
    rows = q.order_by(CoverageGap.gap_type, CoverageGap.competition_name, CoverageGap.season).limit(min(limit, 500)).all()
    return {"total": total, "items": [{
        "id": g.id, "gap_type": g.gap_type, "competition_id": g.competition_id, "competition": g.competition_name,
        "season": g.season, "description": g.description, "missing_count": g.missing_count,
        "details": g.details or {}, "detected_at": g.detected_at.isoformat() if g.detected_at else None,
    } for g in rows]}


def export_coverage(db: Session, fmt: str = "json") -> tuple[str, str]:
    data = coverage_overview(db)
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["scope_type", "scope_key", "scope_label", "status", "earliest_match_date", "latest_match_date",
                    "total_matches", "with_ball_by_ball", "partial", "gaps", "last_audit_at"])
        for s in latest_snapshots(db):
            w.writerow([s["scope_type"], s["scope_key"], s["scope_label"], s["coverage_status"],
                        s["earliest_match_date"], s["latest_match_date"], s["total_matches"],
                        s["matches_with_ball_by_ball"], s["matches_partial"], s["gap_count"], s["last_audit_at"]])
        return buf.getvalue(), "text/csv"
    return json.dumps(data, indent=2, default=str), "application/json"


def list_sources(db: Session) -> list[dict[str, Any]]:
    out = []
    for s in db.query(DataSource).order_by(DataSource.name).all():
        lic = db.query(SourceLicense).filter(SourceLicense.source_id == s.id).order_by(SourceLicense.id.desc()).first()
        out.append({
            "slug": s.slug, "name": s.name, "official_url": s.official_url, "status": s.status,
            "data_types": s.data_types or [], "formats": s.formats or [], "competitions": s.competitions or [],
            "countries": s.countries or [], "women_coverage": s.women_coverage, "youth_coverage": s.youth_coverage,
            "earliest_known_date": s.earliest_known_date.isoformat() if s.earliest_known_date else None,
            "latest_verified_date": s.latest_verified_date.isoformat() if s.latest_verified_date else None,
            "update_frequency": s.update_frequency, "access_method": s.access_method, "auth_required": s.auth_required,
            "rate_limits": s.rate_limits, "license": {
                "name": s.license_name, "url": s.license_url, "terms_url": s.terms_url,
                "attribution": s.attribution_text, "bulk_download": s.bulk_download_permitted,
                "caching": s.caching_permitted, "redistribution": s.redistribution_permitted,
                "commercial_use": s.commercial_use_permitted,
                "decision": lic.decision if lic else s.status, "reviewed_at": lic.reviewed_at.isoformat() if lic and lic.reviewed_at else None,
            },
            "reliability": s.reliability, "known_gaps": s.known_gaps, "notes": s.notes,
            "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
            "last_successful_import_at": s.last_successful_import_at.isoformat() if s.last_successful_import_at else None,
        })
    return out


def import_runs(db: Session, limit: int = 20) -> list[dict[str, Any]]:
    runs = db.query(SourceImportRun).order_by(SourceImportRun.started_at.desc()).limit(limit).all()
    return [{
        "id": r.id, "run_type": r.run_type, "status": r.status, "dry_run": r.dry_run,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        "files_processed": r.files_processed, "matches_inserted": r.matches_inserted,
        "matches_updated": r.matches_updated, "matches_skipped": r.matches_skipped,
        "matches_rejected": r.matches_rejected, "deliveries_inserted": r.deliveries_inserted,
        "warnings_count": r.warnings_count, "errors_count": r.errors_count,
        "parameters": r.parameters or {},
    } for r in runs]
