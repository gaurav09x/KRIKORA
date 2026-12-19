"""Wikidata player enrichment (CC0 1.0).

Joins the Cricsheet Register ESPNcricinfo key (``identifier_sources["key_cricinfo"]``)
to Wikidata property P2697 (Cricinfo player ID) and fills only values that exist:

* country        - P1532 (country for sport), else P27 (country of citizenship)
* date of birth  - P569, only when the precision is day or better
* full name      - English label of the Wikidata item
* photo          - P18 image, served as a Wikimedia Commons thumbnail with credit

Existing values are never overwritten. Players without a Wikidata item, or
without a value for a field, stay NULL and are counted in the report.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.models import DataSource, Player, SourceImportRun

SPARQL_URL = "https://query.wikidata.org/sparql"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
SOURCE_SLUG = "wikidata"
USER_AGENT = "KRIKORA-data-engine/1.0 (local free cricket data app; Wikidata/Commons enrichment)"
BATCH_SIZE = 300
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(value: str | None) -> str:
    text = html.unescape(_TAG_RE.sub("", value or ""))
    return " ".join(text.split()).strip()


def _sparql(ids: list[str], timeout: int = 120) -> list[dict[str, Any]]:
    values = " ".join(f'"{i}"' for i in ids)
    query = f"""
SELECT ?cricinfo ?item ?label ?dob ?p1532Label ?p27Label ?image WHERE {{
  VALUES ?cricinfo {{ {values} }}
  ?item wdt:P2697 ?cricinfo.
  OPTIONAL {{ ?item rdfs:label ?label. FILTER(LANG(?label) = "en") }}
  OPTIONAL {{
    ?item p:P569/psv:P569 ?dobNode.
    ?dobNode wikibase:timeValue ?dob; wikibase:timePrecision ?prec.
    FILTER(?prec >= 11)
  }}
  OPTIONAL {{ ?item wdt:P1532 ?p1532. }}
  OPTIONAL {{ ?item wdt:P27 ?p27. }}
  OPTIONAL {{ ?item wdt:P18 ?image. }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }}
}}
"""
    body = urllib.parse.urlencode({"query": query, "format": "json"}).encode("utf-8")
    req = urllib.request.Request(
        SPARQL_URL, data=body,
        headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json",
                 "Content-Type": "application/x-www-form-urlencoded"},
    )
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.load(resp)
            return data.get("results", {}).get("bindings", [])
        except Exception as exc:  # network or HTTP error: retry twice, then record
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Wikidata SPARQL request failed: {last_error}")


def _photo_url_and_title(image_uri: str) -> tuple[str | None, str | None]:
    marker = "Special:FilePath/"
    if not image_uri or marker not in image_uri:
        return None, None
    encoded = image_uri.split(marker, 1)[1].split("?", 1)[0]
    filename = urllib.parse.unquote(encoded)
    thumb = f"https://commons.wikimedia.org/wiki/Special:FilePath/{encoded}?width=400"
    return thumb, f"File:{filename}"


def fetch_batch(cricinfo_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Query Wikidata for one batch of ESPNcricinfo ids. Returns data per id."""
    bindings = _sparql(cricinfo_ids)
    out: dict[str, dict[str, Any]] = {}
    for row in bindings:
        cid = row.get("cricinfo", {}).get("value")
        if not cid:
            continue
        item = out.setdefault(cid, {
            "qid": None, "label": "", "dob": None, "sport_countries": set(),
            "citizenships": set(), "image": None,
        })
        item_uri = row.get("item", {}).get("value", "")
        if item_uri and not item["qid"]:
            item["qid"] = item_uri.rsplit("/", 1)[-1]
        if not item["label"] and row.get("label", {}).get("value"):
            item["label"] = _clean(row["label"]["value"])
        if item["dob"] is None and row.get("dob", {}).get("value"):
            try:
                item["dob"] = date.fromisoformat(row["dob"]["value"][:10])
            except ValueError:
                pass
        if row.get("p1532Label", {}).get("value"):
            item["sport_countries"].add(row["p1532Label"]["value"])
        if row.get("p27Label", {}).get("value"):
            item["citizenships"].add(row["p27Label"]["value"])
        if item["image"] is None and row.get("image", {}).get("value"):
            item["image"] = row["image"]["value"]
    result: dict[str, dict[str, Any]] = {}
    for cid, item in out.items():
        country = None
        if item["sport_countries"]:
            country = sorted(item["sport_countries"])[0]
        elif item["citizenships"]:
            country = sorted(item["citizenships"])[0]
        thumb, title = _photo_url_and_title(item["image"] or "")
        result[cid] = {
            "qid": item["qid"], "label": item["label"], "dob": item["dob"],
            "country": country, "photo_url": thumb, "photo_title": title,
        }
    return result


def fetch_photo_credits(titles: list[str], timeout: int = 60) -> dict[str, str]:
    """Fetch author and licence for Commons files (50 titles per request)."""
    credits: dict[str, str] = {}
    unique = sorted(set(t for t in titles if t))
    for start in range(0, len(unique), 50):
        chunk = unique[start:start + 50]
        body = urllib.parse.urlencode({
            "action": "query", "titles": "|".join(chunk), "prop": "imageinfo",
            "iiprop": "extmetadata", "format": "json",
        }).encode("utf-8")
        # POST avoids the GET URL length limit for long file names.
        req = urllib.request.Request(COMMONS_API, data=body, headers={
            "User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded",
        })
        data = None
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.load(resp)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429:
                    time.sleep(5 * (attempt + 1))  # rate limited: back off and retry
                else:
                    break
            except Exception:
                break
        if data is None:
            continue
        for page in (data.get("query", {}).get("pages") or {}).values():
            title = page.get("title")
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            artist = _clean((meta.get("Artist") or {}).get("value"))
            license_name = _clean((meta.get("LicenseShortName") or {}).get("value"))
            parts = ["Photo: Wikimedia Commons"]
            if artist:
                parts.append(artist[:160])
            if license_name:
                parts.append(license_name)
            if title:
                credits[title] = " · ".join(parts)[:390]
        time.sleep(1.5)
    return credits


def run_wikidata_enrichment(
    db: Session,
    *,
    dry_run: bool = False,
    limit: int | None = None,
    batch_size: int = BATCH_SIZE,
    verbose: bool = True,
    batch_fetcher: Callable[[list[str]], dict[str, dict[str, Any]]] | None = None,
    credit_fetcher: Callable[[list[str]], dict[str, str]] | None = None,
) -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    source = db.query(DataSource).filter(DataSource.slug == SOURCE_SLUG).one_or_none()
    if source is None:
        raise RuntimeError(f"source {SOURCE_SLUG!r} is not in the source registry; run seed-sources first")
    if source.status != "APPROVED":
        raise RuntimeError(f"source {SOURCE_SLUG!r} has status {source.status}; only APPROVED sources can be ingested")
    fetch_batch_fn = batch_fetcher or fetch_batch
    fetch_credits_fn = credit_fetcher or fetch_photo_credits

    by_cricinfo: dict[str, Player] = {}
    for p in db.query(Player).filter(Player.identifier_sources.isnot(None)).all():
        key = (p.identifier_sources or {}).get("key_cricinfo")
        if key:
            by_cricinfo.setdefault(str(key), p)
    keys = sorted(by_cricinfo)
    if limit:
        keys = keys[:limit]

    stats: dict[str, Any] = {
        "players_with_cricinfo": len(by_cricinfo),
        "players_checked": 0, "batches": 0, "matched_items": 0,
        "country_filled": 0, "dob_filled": 0, "full_name_filled": 0,
        "photo_filled": 0, "already_complete": 0,
        "errors": 0, "error_samples": [],
    }
    run_record: SourceImportRun | None = None
    if not dry_run:
        run_record = SourceImportRun(
            source_id=source.id, run_type="WIKIDATA", status="RUNNING", dry_run=False,
            parameters={"batch_size": batch_size, "limit": limit},
        )
        db.add(run_record)
        db.flush()

    photo_players: list[Player] = []
    photo_titles: list[str] = []
    for start in range(0, len(keys), batch_size):
        chunk = keys[start:start + batch_size]
        try:
            data = fetch_batch_fn(chunk)
        except Exception as exc:
            stats["errors"] += 1
            if len(stats["error_samples"]) < 5:
                stats["error_samples"].append(str(exc)[:200])
            continue
        stats["batches"] += 1
        for cid in chunk:
            player = by_cricinfo[cid]
            stats["players_checked"] += 1
            item = data.get(cid)
            if not item:
                continue
            stats["matched_items"] += 1
            changed = False
            ids = dict(player.identifier_sources or {})
            if item.get("qid") and ids.get("wikidata") != item["qid"]:
                ids["wikidata"] = item["qid"]
                if not dry_run:
                    player.identifier_sources = ids
                changed = True
            if not player.country and item.get("country"):
                stats["country_filled"] += 1
                changed = True
                if not dry_run:
                    player.country = item["country"]
            if player.date_of_birth is None and item.get("dob"):
                stats["dob_filled"] += 1
                changed = True
                if not dry_run:
                    player.date_of_birth = item["dob"]
            label = item.get("label") or ""
            if not player.full_name and label:
                stats["full_name_filled"] += 1
                changed = True
                if not dry_run:
                    player.full_name = label[:250]
            if not player.photo_url and item.get("photo_url"):
                stats["photo_filled"] += 1
                changed = True
                if not dry_run:
                    player.photo_url = item["photo_url"][:500]
                    if item.get("photo_title"):
                        photo_players.append(player)
                        photo_titles.append(item["photo_title"])
            if changed:
                if not dry_run and SOURCE_SLUG not in (player.data_sources or []):
                    player.data_sources = [*(player.data_sources or []), SOURCE_SLUG]
            else:
                stats["already_complete"] += 1
        if not dry_run:
            db.flush()
        if verbose:
            print(f"  ... batch {stats['batches']}: checked={stats['players_checked']} matched={stats['matched_items']} "
                  f"dob={stats['dob_filled']} country={stats['country_filled']} photo={stats['photo_filled']}", flush=True)
        time.sleep(0.2)

    if not dry_run:
        # Fill credits for photos added in this run and for older photo rows that still lack one.
        need_credit = list(photo_players) + [
            p for p in db.query(Player).filter(Player.photo_url.isnot(None)).all()
            if not p.photo_credit or p.photo_credit == "Photo: Wikimedia Commons"
        ]
        titles = []
        for player in need_credit:
            url = player.photo_url or ""
            marker = "Special:FilePath/"
            if marker in url:
                encoded = url.split(marker, 1)[1].split("?", 1)[0]
                titles.append("File:" + urllib.parse.unquote(encoded))
        if titles:
            credits = fetch_credits_fn(titles)
            updated = 0
            for player in need_credit:
                url = player.photo_url or ""
                marker = "Special:FilePath/"
                if marker not in url:
                    continue
                encoded = url.split(marker, 1)[1].split("?", 1)[0]
                title = "File:" + urllib.parse.unquote(encoded)
                credit = credits.get(title)
                if credit and credit != player.photo_credit:
                    player.photo_credit = credit[:400]
                    updated += 1
            stats["credits_updated"] = updated

    finished = datetime.now(timezone.utc)
    if dry_run:
        db.rollback()
    else:
        if run_record is not None:
            run_record.finished_at = finished
            run_record.status = "COMPLETED" if stats["errors"] == 0 else "COMPLETED_WITH_ERRORS"
            run_record.files_processed = stats["batches"]
            run_record.parameters = {**(run_record.parameters or {}), **{
                k: v for k, v in stats.items() if k != "error_samples"
            }}
            run_record.error_summary = "; ".join(stats["error_samples"])
        if source.last_successful_import_at is None or stats["matched_items"] > 0:
            source.last_successful_import_at = finished
        source.notes = (
            "Ingested: player country (P1532/P27), date of birth (P569, day precision or better), "
            "English name label and Commons photo (P18) with credit, joined on key_cricinfo = P2697."
        )
        db.commit()
    out = dict(stats)
    out["dry_run"] = dry_run
    out["run_id"] = run_record.id if run_record is not None else None
    out["duration_seconds"] = round((finished - started).total_seconds(), 2)
    return out
