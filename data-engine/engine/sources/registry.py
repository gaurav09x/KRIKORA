"""Persistent source registry and the researched seed catalogue.

Every source is recorded with its licence, terms, permissions and status.
Nothing is marked APPROVED until its terms have been read; sources whose terms
are unclear stay REVIEW_REQUIRED and are not ingested.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from app.models import DataSource, SourceLicense

RESEARCH_DATE = date(2026, 12, 15)

CRICSHEET_ATTRIBUTION = (
    "Match data provided by Cricsheet (https://cricsheet.org), licensed under the "
    "Open Data Commons Attribution License 1.0 (https://opendatacommons.org/licenses/by/1-0/)."
)

SOURCE_SEED: list[dict] = [
    {
        "slug": "cricsheet",
        "name": "Cricsheet",
        "official_url": "https://cricsheet.org/",
        "data_types": ["fixtures_published_as_matches", "results", "scorecards", "ball_by_ball", "player_profiles_minimal", "venues", "squads", "officials"],
        "formats": ["Test", "ODI", "ODM", "T20", "IT20", "MDM"],
        "competitions": [
            "Internationals (men and women)", "IPL", "BBL", "CPL", "PSL", "The Hundred",
            "County Championship", "One-Day Cup (England)", "T20 Blast", "all other published competitions",
        ],
        "countries": ["worldwide where Cricsheet publishes files (see https://cricsheet.org/matches/)"],
        "women_coverage": "Yes: women's internationals and some women's domestic competitions (separate downloads).",
        "youth_coverage": "Limited: only competitions Cricsheet publishes.",
        "earliest_known_date": date(2001, 1, 1),
        "latest_verified_date": None,
        "update_frequency": "New matches are usually published within days of completion; historical files are occasionally added or corrected.",
        "access_method": "downloadable zip archives of JSON (primary), YAML, CSV and XML",
        "auth_required": False,
        "rate_limits": "No published API quota. Bulk zip archives are offered for download; use a single request per archive and do not hammer the site.",
        "license_name": "Open Data Commons Attribution License 1.0 (ODC-By 1.0); XML data under CC BY 4.0",
        "license_url": "https://cricsheet.org/licensing/",
        "terms_url": "https://opendatacommons.org/licenses/by/1-0/",
        "attribution_text": CRICSHEET_ATTRIBUTION,
        "bulk_download_permitted": "yes",
        "caching_permitted": "yes",
        "redistribution_permitted": "yes (with attribution and licence notice)",
        "commercial_use_permitted": "yes",
        "status": "APPROVED",
        "reliability": "high",
        "known_gaps": (
            "Cricsheet withholds Afghanistan men's matches and Afghanistan Premier League matches. "
            "Some domestic, youth and minor competitions are not covered. Delivery coordinates "
            "(pitch/wagon wheel) are not provided. Company/organisation and country metadata are minimal."
        ),
        "notes": "Primary historical source. Archive contents and latest published date must be verified from the README.txt inside each downloaded archive.",
    },
    {
        "slug": "cricsheet_register",
        "name": "Cricsheet Register (people and venue identifiers)",
        "official_url": "https://cricsheet.org/register/",
        "data_types": ["player_identity", "venue_identity", "officials_identity"],
        "formats": ["register"],
        "competitions": ["all"],
        "countries": ["worldwide"],
        "women_coverage": "Yes",
        "youth_coverage": "unknown",
        "earliest_known_date": None,
        "latest_verified_date": None,
        "update_frequency": "Updated alongside match data.",
        "access_method": "downloadable register files",
        "auth_required": False,
        "rate_limits": "Single archive download.",
        "license_name": "Open Data Commons Attribution License 1.0 (ODC-By 1.0)",
        "license_url": "https://cricsheet.org/register/",
        "terms_url": "https://opendatacommons.org/licenses/by/1-0/",
        "attribution_text": CRICSHEET_ATTRIBUTION,
        "bulk_download_permitted": "yes",
        "caching_permitted": "yes",
        "redistribution_permitted": "yes (with attribution)",
        "commercial_use_permitted": "yes",
        "status": "APPROVED",
        "reliability": "high",
        "known_gaps": "The Register has identifiers and name variations only. It has no batting/bowling styles, playing roles or dates of birth.",
        "notes": "Ingested: external person/venue identifiers and name variations for entities matched by Cricsheet id (python -m engine.cli register).",
    },
    {
        "slug": "historical_scorecards",
        "name": "Historical scorecards 1980+ (ODI and Test, no ball-by-ball)",
        "official_url": "https://www.kaggle.com/datasets/bhuvaneshprasad/odi-matches-historical-data-since-1971",
        "data_types": ["results", "scorecards", "player_profiles_minimal", "venues", "squads", "officials"],
        "formats": ["Test", "ODI"],
        "competitions": ["men's Test matches", "men's One-Day Internationals"],
        "countries": ["worldwide (men's international cricket)"],
        "women_coverage": "No: the dataset holds men's ODI and Test matches only.",
        "youth_coverage": "No",
        "earliest_known_date": date(1980, 1, 1),
        "latest_verified_date": date(2023, 12, 26),
        "update_frequency": "Static community dataset (last updated 2024); no further updates expected.",
        "access_method": "CSV files (Kaggle dataset; mirrored on Hugging Face: bhuvaneshprasad/odi-cricket-dataset-1971-2014 and test-cricket-dataset-1877-2014)",
        "auth_required": False,
        "rate_limits": "One bulk download per file.",
        "license_name": "Apache License 2.0 as declared by the dataset publisher; scorecards compiled from public cricket records (ESPNcricinfo)",
        "license_url": "https://www.apache.org/licenses/LICENSE-2.0",
        "terms_url": "https://www.kaggle.com/datasets/bhuvaneshprasad/odi-matches-historical-data-since-1971",
        "attribution_text": "Historical scorecards (1980 onward, no ball-by-ball) from the community dataset by Bhuvanesh Prasad (Kaggle / Hugging Face), declared Apache 2.0. Scorecards compiled from public cricket records (ESPNcricinfo).",
        "bulk_download_permitted": "yes",
        "caching_permitted": "yes",
        "redistribution_permitted": "yes (Apache 2.0 as declared); underlying scorecards are factual records compiled from public sources",
        "commercial_use_permitted": "yes (Apache 2.0 as declared)",
        "status": "APPROVED",
        "reliability": "medium: community-compiled; totals, results and squads checked for consistency on import; some old cards lack bowler/keeper detail",
        "known_gaps": "No ball-by-ball data. No women's, T20 or domestic matches. Dataset ends December 2023. Extras are not broken down by type in the source; many old cards lack the bowler or fielders for a dismissal. Used only where Cricsheet has no match with the same id.",
        "notes": "Imported with python -m engine.cli import-historical. Fill-only for existing players; never replaces Cricsheet matches.",
    },
    {
        "slug": "geonames",
        "name": "GeoNames (city and country names)",
        "official_url": "https://www.geonames.org/",
        "data_types": ["venue_country_enrichment"],
        "formats": ["geo"],
        "competitions": ["n/a"],
        "countries": ["worldwide"],
        "women_coverage": "n/a",
        "youth_coverage": "n/a",
        "earliest_known_date": None,
        "latest_verified_date": None,
        "update_frequency": "Continuously updated gazetteer.",
        "access_method": "Bulk download of cities15000.zip and countryInfo.txt",
        "auth_required": False,
        "rate_limits": "No key needed; download once and keep local copy.",
        "license_name": "Creative Commons Attribution 4.0 International (CC BY 4.0)",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "terms_url": "http://download.geonames.org/export/dump/readme.txt",
        "attribution_text": "Place names from GeoNames (https://www.geonames.org/), licensed under CC BY 4.0.",
        "bulk_download_permitted": "yes",
        "caching_permitted": "yes",
        "redistribution_permitted": "yes (with attribution)",
        "commercial_use_permitted": "yes",
        "status": "APPROVED",
        "reliability": "high for place names; city names can be ambiguous, so a curated cricket venue table is applied first.",
        "known_gaps": "Only used to fill venue country from the match city. Ambiguous or missing cities use the curated table in engine/enrichment/countries.py; unresolved venues stay NULL.",
        "notes": "Enrichment source (not match data). Run python -m engine.cli enrich-countries after a match import.",
    },
    {
        "slug": "wikidata",
        "name": "Wikidata",
        "official_url": "https://www.wikidata.org/",
        "data_types": ["player_profiles_minimal"],
        "formats": ["knowledge_base"],
        "competitions": ["all"],
        "countries": ["worldwide"],
        "women_coverage": "Yes (where items exist)",
        "youth_coverage": "unknown",
        "earliest_known_date": None,
        "latest_verified_date": None,
        "update_frequency": "Community edited (continuous).",
        "access_method": "SPARQL endpoint (https://query.wikidata.org/sparql) and dumps; Cricsheet Register key_cricinfo joins to Wikidata property P2697 (Cricinfo player ID).",
        "auth_required": False,
        "rate_limits": "Use batched queries and a clear user agent; heavy queries may be limited.",
        "license_name": "CC0 1.0 public domain dedication",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "terms_url": "https://www.wikidata.org/wiki/Wikidata:Data_access",
        "attribution_text": "Structured data from Wikidata (https://www.wikidata.org/), CC0 1.0.",
        "bulk_download_permitted": "yes",
        "caching_permitted": "yes",
        "redistribution_permitted": "yes",
        "commercial_use_permitted": "yes",
        "status": "APPROVED",
        "reliability": "medium (community sourced; coverage is partial)",
        "known_gaps": "Only covers people who have a Wikidata item linked to an ESPNcricinfo id. Date of birth and country of citizenship are common; batting/bowling style and playing role are not consistently present.",
        "notes": "Researched for player country, date of birth and playing role enrichment. Not ingested yet: planned join is Cricsheet Register key_cricinfo = Wikidata P2697, store only values that exist, leave gaps NULL.",
    },
    {
        "slug": "opencricket_api",
        "name": "OpenCricket API",
        "official_url": "https://opencricketapi.com/",
        "data_types": ["results", "scorecards", "ball_by_ball", "standings", "live_scores", "fixtures"],
        "formats": ["Test", "ODI", "T20I", "league T20"],
        "competitions": ["internationals and major T20 leagues"],
        "countries": ["worldwide"],
        "women_coverage": "Yes (archive derived from Cricsheet)",
        "youth_coverage": "unknown",
        "earliest_known_date": date(2001, 1, 1),
        "latest_verified_date": None,
        "update_frequency": "Live scores refreshed about every 20 seconds (paid plans only).",
        "access_method": "REST API with bearer key",
        "auth_required": True,
        "rate_limits": "Starter free: 1,000 requests/month, 10/minute, last 12 months only, no live scores, no ball-by-ball. Developer paid ($14/month): 250,000 requests/month, full archive, live scores, fixtures.",
        "license_name": "Proprietary API terms; archive derived from Cricsheet ODC-By 1.0 and ESPN public scoreboard",
        "license_url": "https://opencricketapi.com/terms",
        "terms_url": "https://opencricketapi.com/terms",
        "attribution_text": "OpenCricket API terms require not misrepresenting the source; Cricsheet attribution applies to derived archive data.",
        "bulk_download_permitted": "no",
        "caching_permitted": "not clearly permitted for redistribution",
        "redistribution_permitted": "no (free key is per-account; do not publish or share keys)",
        "commercial_use_permitted": "unclear",
        "status": "RESTRICTED",
        "reliability": "medium",
        "known_gaps": "Live scores and full archive require a paid plan; free tier is limited to 1,000 requests/month and 12 months of matches. Not used because KRIKORA must be zero recurring cost and must not redistribute data it is not licensed to.",
        "notes": "Re-evaluate only if a free tier with redistribution rights and live scores appears.",
    },
    {
        "slug": "espn_scoreboard",
        "name": "ESPNcricinfo public scoreboard",
        "official_url": "https://www.espncricinfo.com/",
        "data_types": ["live_scores", "fixtures", "results"],
        "formats": ["all"],
        "competitions": ["all"],
        "countries": ["worldwide"],
        "women_coverage": "Yes",
        "youth_coverage": "unknown",
        "earliest_known_date": None,
        "latest_verified_date": None,
        "update_frequency": "Live",
        "access_method": "Undocumented public endpoints (no public API licence)",
        "auth_required": False,
        "rate_limits": "None published",
        "license_name": "ESPN Terms of Use (no open licence)",
        "license_url": "https://www.espn.com/espn/story/_/page/disneyterms/terms-of-use",
        "terms_url": "https://www.espn.com/espn/story/_/page/disneyterms/terms-of-use",
        "attribution_text": "n/a",
        "bulk_download_permitted": "no",
        "caching_permitted": "no",
        "redistribution_permitted": "no",
        "commercial_use_permitted": "no",
        "status": "REJECTED",
        "reliability": "high (but not legally reusable)",
        "known_gaps": "Scraping public scoreboards would violate terms of use. KRIKORA does not scrape it.",
        "notes": "Rejected. Some commercial APIs (including OpenCricket) source live data from this scoreboard; that does not grant KRIKORA redistribution rights.",
    },
    {
        "slug": "cricketdatabase",
        "name": "Cricket Database",
        "official_url": "https://cricketdatabase.com/",
        "data_types": ["results", "scorecards", "statistics"],
        "formats": ["unknown"],
        "competitions": ["unknown"],
        "countries": ["unknown"],
        "women_coverage": "unknown",
        "youth_coverage": "unknown",
        "earliest_known_date": None,
        "latest_verified_date": None,
        "update_frequency": "unknown",
        "access_method": "unknown",
        "auth_required": False,
        "rate_limits": "unknown",
        "license_name": "unknown",
        "license_url": "",
        "terms_url": "https://cricketdatabase.com/",
        "attribution_text": "",
        "bulk_download_permitted": "unknown",
        "caching_permitted": "unknown",
        "redistribution_permitted": "unknown",
        "commercial_use_permitted": "unknown",
        "status": "REVIEW_REQUIRED",
        "reliability": "unknown",
        "known_gaps": "Licence and download permissions have not been verified from primary sources. Must not be ingested until reviewed.",
        "notes": "Awaiting manual licence review.",
    },
    {
        "slug": "krikora_community",
        "name": "KRIKORA Community Scoring",
        "official_url": "local://community",
        "data_types": ["community_scorecards", "community_ball_by_ball"],
        "formats": ["T20", "ODI", "Test", "custom"],
        "competitions": ["community matches created by scorers"],
        "countries": ["worldwide"],
        "women_coverage": "n/a",
        "youth_coverage": "n/a",
        "earliest_known_date": None,
        "latest_verified_date": None,
        "update_frequency": "Real-time as entered by scorers",
        "access_method": "in-app scoring",
        "auth_required": True,
        "rate_limits": "Application-level limits per scorer key.",
        "license_name": "KRIKORA community terms (contributor-entered)",
        "license_url": "",
        "terms_url": "",
        "attribution_text": "Community-scored, unverified. Never mixed with official data.",
        "bulk_download_permitted": "n/a",
        "caching_permitted": "yes",
        "redistribution_permitted": "in-app only",
        "commercial_use_permitted": "n/a",
        "status": "APPROVED",
        "reliability": "unverified",
        "known_gaps": "Quality depends on scorers; records are labelled COMMUNITY_UNVERIFIED.",
        "notes": "Internal source. Stored in separate community_* tables.",
    },
]


def seed_sources(db: Session) -> int:
    """Insert or refresh the source registry seed. Returns the number of sources written."""
    now = datetime.now(timezone.utc)
    count = 0
    for item in SOURCE_SEED:
        data = dict(item)
        existing = db.query(DataSource).filter(DataSource.slug == data["slug"]).one_or_none()
        if existing is None:
            src = DataSource(**data, last_checked_at=now)
            db.add(src)
            db.flush()
            db.add(SourceLicense(
                source_id=src.id,
                license_name=src.license_name,
                license_url=src.license_url,
                terms_url=src.terms_url,
                attribution_required=bool(src.attribution_text),
                attribution_text=src.attribution_text,
                review_notes=src.notes,
                reviewed_by="research-seed",
                reviewed_at=now,
                decision=src.status,
            ))
        else:
            for key, value in data.items():
                setattr(existing, key, value)
            existing.last_checked_at = now
            lic = db.query(SourceLicense).filter(SourceLicense.source_id == existing.id).first()
            if lic is None:
                db.add(SourceLicense(
                    source_id=existing.id, license_name=existing.license_name,
                    license_url=existing.license_url, terms_url=existing.terms_url,
                    attribution_required=bool(existing.attribution_text),
                    attribution_text=existing.attribution_text, review_notes=existing.notes,
                    reviewed_by="research-seed", reviewed_at=now, decision=existing.status,
                ))
            else:
                lic.license_name = existing.license_name
                lic.license_url = existing.license_url
                lic.terms_url = existing.terms_url
                lic.attribution_text = existing.attribution_text
                lic.decision = existing.status
                lic.reviewed_at = now
        count += 1
    db.flush()
    return count
