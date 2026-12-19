"""Coverage auditor: calculates what KRIKORA actually holds, deduces gaps and
writes coverage snapshots, gap records and exportable reports.

Coverage is always computed from stored records. A source's marketing claim is
never used as evidence.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import (
    Competition,
    CompetitionSeason,
    CoverageGap,
    CoverageSnapshot,
    DataSource,
    Match,
    SourceFile,
)

STATUS_COMPLETE = "COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE"
STATUS_PARTIAL = "PARTIAL"
STATUS_GAPS = "GAPS_IDENTIFIED"
STATUS_NOT_AVAILABLE = "NOT_AVAILABLE"
STATUS_NOT_VERIFIED = "NOT_VERIFIED"
STATUS_RESTRICTED = "RESTRICTED_BY_LICENSE"

ALL_STATUSES = (
    STATUS_COMPLETE, STATUS_PARTIAL, STATUS_GAPS, STATUS_NOT_AVAILABLE,
    STATUS_NOT_VERIFIED, STATUS_RESTRICTED,
)


def load_catalogues(manifest_dir: Path) -> dict[str, dict[str, Any]]:
    """Load source catalogue manifests parsed from archive README files."""
    catalogues: dict[str, dict[str, Any]] = {}
    if not manifest_dir.exists():
        return catalogues
    for path in sorted(manifest_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if "entries" in data:
            catalogues[path.stem] = data
    return catalogues


def _load_manifest(manifest_dir: Path, archive_stem: str) -> dict[str, Any] | None:
    path = manifest_dir / f"{archive_stem}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def _metrics(rows: list[dict[str, Any]], today) -> dict[str, Any]:
    total = len(rows)
    if total == 0:
        return {
            "total_matches": 0, "matches_with_scorecard": 0, "matches_with_ball_by_ball": 0,
            "matches_partial": 0, "matches_verified": 0, "new_matches_recent": 0,
            "earliest_match_date": None, "latest_match_date": None,
        }
    dates = [r["match_date"] for r in rows if r["match_date"] is not None]
    bbb = sum(1 for r in rows if r["has_ball_by_ball"])
    partial = sum(1 for r in rows if not r["has_ball_by_ball"] or r["data_completeness"] != "BALL_BY_BALL")
    verified = sum(1 for r in rows if r["verification_status"] == "SOURCE_VERIFIED")
    recent_cutoff = today - timedelta(days=30)
    return {
        "total_matches": total,
        "matches_with_scorecard": total - partial,
        "matches_with_ball_by_ball": bbb,
        "matches_partial": partial,
        "matches_verified": verified,
        "new_matches_recent": sum(1 for r in rows if r["match_date"] is not None and r["match_date"] >= recent_cutoff),
        "earliest_match_date": min(dates) if dates else None,
        "latest_match_date": max(dates) if dates else None,
    }


class CoverageAuditor:
    def __init__(self, db: Session, manifest_dir: Path, report_dir: Path) -> None:
        self.db = db
        self.manifest_dir = Path(manifest_dir)
        self.report_dir = Path(report_dir)
        self.catalogues = load_catalogues(self.manifest_dir)
        self.snapshots: list[CoverageSnapshot] = []
        self.gaps: list[CoverageGap] = []

    # --------------------------------------------------------------- helpers
    def _match_rows(self) -> list[dict[str, Any]]:
        rows = self.db.query(
            Match.id, Match.source_match_id, Match.match_type, Match.gender, Match.team_type,
            Match.competition_id, Match.season, Match.match_date, Match.has_ball_by_ball,
            Match.data_completeness, Match.verification_status, Match.event_match_number,
            Match.source_id,
        ).all()
        return [dict(r._mapping) for r in rows]

    def _snapshot(self, scope_type: str, scope_key: str, scope_label: str, rows: list[dict[str, Any]],
                  status: str, source_slug: str = "", details: dict | None = None,
                  last_sync: datetime | None = None, now: datetime | None = None,
                  gap_count: int = 0, group: str = "latest") -> CoverageSnapshot:
        now = now or datetime.now(timezone.utc)
        m = _metrics(rows, now.date())
        snap = CoverageSnapshot(
            snapshot_group=group, scope_type=scope_type, scope_key=scope_key, scope_label=scope_label,
            earliest_match_date=m["earliest_match_date"], latest_match_date=m["latest_match_date"],
            total_matches=m["total_matches"], matches_with_scorecard=m["matches_with_scorecard"],
            matches_with_ball_by_ball=m["matches_with_ball_by_ball"], matches_partial=m["matches_partial"],
            matches_verified=m["matches_verified"], new_matches_recent=m["new_matches_recent"],
            gap_count=gap_count, coverage_status=status, source_slug=source_slug,
            last_sync_at=last_sync, last_audit_at=now, details=details or {},
        )
        self.snapshots.append(snap)
        return snap

    def _catalogue_check(self, rows: list[dict[str, Any]], scope_filter) -> dict[str, Any]:
        """Compare local matches in scope with the imported catalogue manifests."""
        local_ids = {r["source_match_id"] for r in rows}
        if not self.catalogues:
            return {"catalogue_known": False, "catalogue_ids": 0, "missing_ids": [], "extra_ids": []}
        catalogue_ids: set[str] = set()
        for cat in self.catalogues.values():
            for entry in cat.get("entries", []):
                if scope_filter(entry):
                    catalogue_ids.add(str(entry["id"]))
        if not catalogue_ids:
            return {"catalogue_known": False, "catalogue_ids": 0, "missing_ids": [], "extra_ids": []}
        missing = sorted(catalogue_ids - local_ids)
        extra = sorted(local_ids - catalogue_ids)
        return {
            "catalogue_known": True, "catalogue_ids": len(catalogue_ids),
            "missing_ids": missing[:50], "missing_count": len(missing),
            "extra_ids": extra[:50], "extra_count": len(extra),
        }

    def _status_for(self, rows: list[dict[str, Any]], gaps: int, catalogue: dict[str, Any],
                    source_status: str) -> str:
        if not rows:
            return STATUS_NOT_AVAILABLE
        if source_status in ("RESTRICTED", "REVIEW_REQUIRED", "REJECTED"):
            return STATUS_RESTRICTED
        if gaps > 0 or catalogue.get("missing_count", 0) > 0:
            return STATUS_GAPS
        if catalogue.get("catalogue_known"):
            return STATUS_COMPLETE
        return STATUS_PARTIAL

    # ------------------------------------------------------------------ audit
    def run(self) -> dict[str, Any]:
        db = self.db
        now = datetime.now(timezone.utc)
        rows = self._match_rows()
        sources = {s.id: s for s in db.query(DataSource).all()}
        source_slug_by_id = {sid: s.slug for sid, s in sources.items()}
        cricsheet_id = next((s.id for s in sources.values() if s.slug == "cricsheet"), None)
        cricsheet_status = sources[cricsheet_id].status if cricsheet_id in sources else "UNKNOWN"
        last_sync = max((s.last_successful_import_at for s in sources.values() if s.last_successful_import_at), default=None)
        comps = {c.id: c for c in db.query(Competition).all()}

        # Clear previous latest snapshots and unresolved gaps.
        db.query(CoverageSnapshot).filter(CoverageSnapshot.snapshot_group == "latest").delete(synchronize_session=False)
        db.query(CoverageGap).delete(synchronize_session=False)
        db.flush()

        # 1) Catalogue gap detection
        local_ids = {r["source_match_id"] for r in rows}
        local_by_id = {r["source_match_id"]: r for r in rows}
        gap_records: list[CoverageGap] = []
        for archive, cat in self.catalogues.items():
            for entry in cat.get("entries", []):
                mid = str(entry["id"])
                if mid not in local_ids:
                    gap_records.append(CoverageGap(
                        source_slug="cricsheet", competition_name=entry.get("event") or "",
                        season=str(entry.get("date", ""))[:4], gap_type="CATALOGUE_MISSING",
                        description=f"Match {mid} ({entry.get('date')}, {entry.get('event') or 'no event'}) is listed in archive {archive} but is not stored.",
                        missing_count=1, details={"match_id": mid, "archive": archive, "entry": entry},
                    ))

        # 2) Match-number holes inside league seasons (e.g. IPL 1..N)
        league_groups: dict[tuple[int, str], list[dict[str, Any]]] = {}
        for r in rows:
            if r["event_match_number"] and r["team_type"] in ("club", "franchise"):
                league_groups.setdefault((r["competition_id"], r["season"]), []).append(r)
        number_gap_count_by_group: dict[tuple[int, str], int] = {}
        for key, group in league_groups.items():
            numbers = sorted({r["event_match_number"] for r in group})
            if len(numbers) < 2:
                continue
            holes = sorted(set(range(numbers[0], numbers[-1] + 1)) - set(numbers))
            if holes:
                number_gap_count_by_group[key] = len(holes)
                comp = comps.get(key[0])
                gap_records.append(CoverageGap(
                    source_slug="cricsheet", competition_id=key[0],
                    competition_name=comp.name if comp else "", season=key[1],
                    gap_type="MISSING_MATCH_NUMBER",
                    description=f"{len(holes)} match number(s) missing in {comp.name if comp else key[0]} season {key[1]}: {holes[:20]}",
                    missing_count=len(holes), details={"missing_numbers": holes[:100]},
                ))

        # 3) Calendar holes inside league seasons (> 30 days between consecutive matches)
        date_gap_count_by_group: dict[tuple[int, str], int] = {}
        group_dates: dict[tuple[int, str], list] = {}
        for r in rows:
            if r["team_type"] in ("club", "franchise") and r["match_date"] is not None:
                group_dates.setdefault((r["competition_id"], r["season"]), []).append(r["match_date"])
        for key, dates in group_dates.items():
            dates = sorted(dates)
            gaps_found = []
            for a, b in zip(dates, dates[1:]):
                if (b - a).days > 30:
                    gaps_found.append({"from": a.isoformat(), "to": b.isoformat(), "days": (b - a).days})
            if gaps_found:
                date_gap_count_by_group[key] = len(gaps_found)
                comp = comps.get(key[0])
                gap_records.append(CoverageGap(
                    source_slug="cricsheet", competition_id=key[0],
                    competition_name=comp.name if comp else "", season=key[1],
                    gap_type="DATE_GAP",
                    description=f"{len(gaps_found)} gap(s) longer than 30 days inside {comp.name if comp else key[0]} season {key[1]}",
                    missing_count=len(gaps_found), details={"gaps": gaps_found[:20]},
                ))

        # 4) Matches with scorecard summary but no ball-by-ball
        #    Scorecard-only historical matches are stored without deliveries by design (the source
        #    has no ball-by-ball), so they count as partial but do not create a gap record.
        for r in rows:
            if not r["has_ball_by_ball"] and source_slug_by_id.get(r["source_id"]) != "historical_scorecards":
                gap_records.append(CoverageGap(
                    source_slug=source_slug_by_id.get(r["source_id"], "cricsheet"),
                    competition_id=r["competition_id"], competition_name=comps[r["competition_id"]].name if r["competition_id"] in comps else "",
                    season=r["season"], gap_type="NO_BALL_BY_BALL",
                    description=f"Match {r['source_match_id']} has no delivery-level data in the source.",
                    missing_count=1, details={"match_id": r["source_match_id"]},
                ))
        db.add_all(gap_records)
        db.flush()
        self.gaps = gap_records

        gaps_by_comp: dict[int, int] = {}
        for g in gap_records:
            if g.competition_id:
                gaps_by_comp[g.competition_id] = gaps_by_comp.get(g.competition_id, 0) + 1

        def makeup(rows_subset: list[dict[str, Any]]) -> dict[str, Any]:
            return {r["source_match_id"]: r for r in rows_subset}

        # ---- Overall
        all_rows = list(local_by_id.values())
        overall_cat = self._catalogue_check(all_rows, lambda e: True)
        overall_status = self._status_for(all_rows, len(gap_records), overall_cat, cricsheet_status)
        total_gaps = len(gap_records)
        self._snapshot("OVERALL", "all", "All matches", all_rows, overall_status,
                       source_slug="cricsheet", last_sync=last_sync, now=now, gap_count=total_gaps,
                       details={"catalogues": sorted(self.catalogues.keys()), **overall_cat,
                                "note": "Coverage is calculated from stored records and imported source catalogues only."})

        # ---- By source
        for sid, src in sources.items():
            srows = [r for r in rows if r["source_id"] == sid]
            if not srows and src.slug not in ("cricsheet",):
                continue
            self._snapshot("SOURCE", src.slug, src.name, srows,
                           self._status_for(srows, total_gaps if src.slug == "cricsheet" else 0, overall_cat, src.status),
                           source_slug=src.slug, last_sync=src.last_successful_import_at, now=now,
                           gap_count=total_gaps if src.slug == "cricsheet" else 0,
                           details={"license": src.license_name, "attribution": src.attribution_text, "source_status": src.status})

        # ---- By format
        formats = sorted({r["match_type"] for r in rows})
        for fmt in formats:
            frows = [r for r in rows if r["match_type"] == fmt]
            cat = self._catalogue_check(frows, lambda e, f=fmt: str(e.get("match_type", "")).upper() == f.upper() or (
                f.upper() == "T20" and str(e.get("match_type", "")).upper() == "IT20"))
            fgaps = sum(1 for g in gap_records if (g.details or {}).get("entry", {}).get("match_type") == fmt)
            status = STATUS_GAPS if (cat.get("missing_count", 0) or fgaps) else (STATUS_COMPLETE if cat.get("catalogue_known") else STATUS_PARTIAL)
            if any(r["data_completeness"] != "BALL_BY_BALL" for r in frows
                   if source_slug_by_id.get(r["source_id"]) != "historical_scorecards"):
                status = STATUS_GAPS if status != STATUS_COMPLETE else STATUS_GAPS
            self._snapshot("FORMAT", fmt, fmt, frows, status, source_slug="cricsheet", now=now,
                           last_sync=last_sync, gap_count=fgaps, details=cat)

        # ---- By gender
        for gender in sorted({r["gender"] for r in rows}):
            grows = [r for r in rows if r["gender"] == gender]
            cat = self._catalogue_check(grows, lambda e, g=gender: str(e.get("gender", "")) == g)
            status = STATUS_GAPS if cat.get("missing_count", 0) else (STATUS_COMPLETE if cat.get("catalogue_known") else STATUS_PARTIAL)
            self._snapshot("GENDER", gender, gender.title(), grows, status, source_slug="cricsheet",
                           now=now, last_sync=last_sync, details=cat)

        # ---- By competition and by competition season
        by_comp: dict[int, list[dict[str, Any]]] = {}
        for r in rows:
            if r["competition_id"] is not None:
                by_comp.setdefault(r["competition_id"], []).append(r)
        for comp_id, crows in by_comp.items():
            comp = comps.get(comp_id)
            if comp is None:
                continue
            cgaps = gaps_by_comp.get(comp_id, 0)
            cat = self._catalogue_check(crows, lambda e, n=comp.name: (e.get("event") or "") == n)
            status = self._status_for(crows, cgaps, cat, cricsheet_status)
            self._snapshot("COMPETITION", str(comp_id), comp.name, crows, status, source_slug="cricsheet",
                           now=now, last_sync=last_sync, gap_count=cgaps,
                           details={"match_types": comp.match_types, "gender": comp.gender, "competition_type": comp.competition_type, **cat})
            seasons: dict[str, list[dict[str, Any]]] = {}
            for r in crows:
                seasons.setdefault(r["season"], []).append(r)
            for season, srows in sorted(seasons.items()):
                key = (comp_id, season)
                season_gaps = number_gap_count_by_group.get(key, 0) + date_gap_count_by_group.get(key, 0)
                scat = self._catalogue_check(
                    srows,
                    lambda e, n=comp.name, s=season: (e.get("event") or "") == n and self._entry_in_season(e, s),
                )
                sstatus = self._status_for(srows, season_gaps + scat.get("missing_count", 0), scat, cricsheet_status)
                self._snapshot("SEASON", f"{comp_id}:{season}", f"{comp.name} {season}", srows, sstatus,
                               source_slug="cricsheet", now=now, last_sync=last_sync,
                               gap_count=season_gaps + scat.get("missing_count", 0),
                               details={"competition_id": comp_id, "season": season, **scat})

        # ---- Country: source does not supply country metadata
        self._snapshot("COUNTRY", "all", "Country breakdown", [], STATUS_NOT_AVAILABLE,
                       source_slug="cricsheet", now=now, last_sync=last_sync,
                       details={"reason": "Cricsheet match files do not include a country field. Country splits need an approved enrichment source."})

        db.add_all(self.snapshots)
        db.flush()

        # Integrity audit timestamp on coverage snapshots and report files
        summary = self.export_reports(now)
        db.commit()
        return summary

    @staticmethod
    def _entry_in_season(entry: dict[str, Any], season: str) -> bool:
        date_str = str(entry.get("date", ""))
        if not date_str:
            return False
        year = date_str[:4]
        if season == year:
            return True
        # Seasons such as 2023/24 span two calendar years
        if "/" in season:
            parts = season.split("/")
            if len(parts[0]) == 4:
                start = parts[0]
                try:
                    end_year = int(start) + 1
                except ValueError:
                    return False
                short = parts[1]
                return year == start or year == f"{end_year - 1}{short}" or (year == str(end_year) and date_str[5:7] < "08")
        return False

    # --------------------------------------------------------------- reports
    def export_reports(self, now: datetime | None = None) -> dict[str, Any]:
        now = now or datetime.now(timezone.utc)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        snaps = [s for s in self.snapshots]
        overall = next((s for s in snaps if s.scope_type == "OVERALL"), None)

        def snap_dict(s: CoverageSnapshot) -> dict[str, Any]:
            return {
                "scope_type": s.scope_type, "scope_key": s.scope_key, "scope_label": s.scope_label,
                "coverage_status": s.coverage_status,
                "earliest_match_date": s.earliest_match_date.isoformat() if s.earliest_match_date else None,
                "latest_match_date": s.latest_match_date.isoformat() if s.latest_match_date else None,
                "total_matches": s.total_matches, "matches_with_scorecard": s.matches_with_scorecard,
                "matches_with_ball_by_ball": s.matches_with_ball_by_ball, "matches_partial": s.matches_partial,
                "matches_verified": s.matches_verified, "new_matches_recent": s.new_matches_recent,
                "gap_count": s.gap_count, "source_slug": s.source_slug,
                "last_sync_at": s.last_sync_at.isoformat() if s.last_sync_at else None,
                "last_audit_at": now.isoformat(), "details": s.details,
            }

        summary = {
            "audited_at": now.isoformat(),
            "overall": snap_dict(overall) if overall else None,
            "by_status": {st: sum(1 for s in snaps if s.coverage_status == st) for st in ALL_STATUSES},
            "formats": [snap_dict(s) for s in snaps if s.scope_type == "FORMAT"],
            "genders": [snap_dict(s) for s in snaps if s.scope_type == "GENDER"],
            "sources": [snap_dict(s) for s in snaps if s.scope_type == "SOURCE"],
            "competitions": [snap_dict(s) for s in snaps if s.scope_type == "COMPETITION"],
            "countries": [snap_dict(s) for s in snaps if s.scope_type == "COUNTRY"],
            "gap_total": len(self.gaps),
            "gaps_by_type": {},
            "catalogues": {k: {"entries": v.get("total", len(v.get("entries", []))), "archive": v.get("archive")} for k, v in self.catalogues.items()},
        }
        for g in self.gaps:
            summary["gaps_by_type"][g.gap_type] = summary["gaps_by_type"].get(g.gap_type, 0) + 1
        (self.report_dir / "coverage_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
        (self.report_dir / "coverage_snapshots.json").write_text(
            json.dumps([snap_dict(s) for s in snaps], indent=1, default=str), encoding="utf-8")

        with (self.report_dir / "coverage_by_competition.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["competition", "format", "gender", "latest_match_date", "earliest_match_date", "matches",
                        "with_ball_by_ball", "partial", "gaps", "coverage_status"])
            for s in snaps:
                if s.scope_type == "COMPETITION":
                    w.writerow([s.scope_label, ",".join((s.details or {}).get("match_types", [])),
                                (s.details or {}).get("gender", ""),
                                s.latest_match_date.isoformat() if s.latest_match_date else "",
                                s.earliest_match_date.isoformat() if s.earliest_match_date else "",
                                s.total_matches, s.matches_with_ball_by_ball, s.matches_partial,
                                s.gap_count, s.coverage_status])
        with (self.report_dir / "coverage_by_season.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["competition", "season", "earliest_match_date", "latest_match_date", "matches",
                        "with_ball_by_ball", "gaps", "coverage_status"])
            for s in snaps:
                if s.scope_type == "SEASON":
                    w.writerow([(s.details or {}).get("competition_id", ""), (s.details or {}).get("season", ""),
                                s.earliest_match_date.isoformat() if s.earliest_match_date else "",
                                s.latest_match_date.isoformat() if s.latest_match_date else "",
                                s.total_matches, s.matches_with_ball_by_ball, s.gap_count, s.coverage_status])
        with (self.report_dir / "coverage_gaps.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["gap_type", "competition", "season", "missing_count", "description"])
            for g in self.gaps:
                w.writerow([g.gap_type, g.competition_name, g.season, g.missing_count, g.description])
        return summary
