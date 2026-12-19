# DATA LICENCES AND ATTRIBUTION

## Cricsheet — Open Data Commons Attribution License 1.0 (ODC-By 1.0)
- Applies to: all Cricsheet match data used by KRIKORA (JSON downloads: tests, ODIs, T20s, IPL) and the Cricsheet Register.
- Licence page: https://cricsheet.org/licensing/ — full text: https://opendatacommons.org/licenses/by/1-0/
- XML match data is licensed CC BY 4.0 (not used).
- Required attribution (ODC-By 1.0): credit the source and mention the licence. KRIKORA uses:

  > Match data provided by Cricsheet (https://cricsheet.org), licensed under the Open Data Commons Attribution License 1.0 (https://opendatacommons.org/licenses/by/1-0/).

- Where attribution appears: API root, `/api/v1/data-sources`, match centre payload (`data.source.attribution`), OpenAPI description, Android app (Home footer and Match Centre data-source section), README.
- Permissions: share, adapt, redistribute and commercial use permitted with attribution and licence notice. Bulk download via the offered zip archives is permitted. Caching is permitted. KRIKORA keeps original zips in `data/raw/zips` and normalized records separately.
- Share-alike does **not** apply to ODC-By (attribution only).
- Recorded in: `data_sources` (`slug=cricsheet`, status `APPROVED`) and `source_licenses` row (decision `APPROVED`, reviewed 16 Dec 2026).

## GeoNames — Creative Commons Attribution 4.0 International (CC BY 4.0)
- Applies to: city/country names used to fill venue country (`data/raw/geo/cities15000.zip`, `countryInfo.txt`).
- Licence page: https://creativecommons.org/licenses/by/4.0/ — readme: http://download.geonames.org/export/dump/readme.txt
- Required attribution: place names from GeoNames (https://www.geonames.org/), licensed under CC BY 4.0.
- Used only as enrichment; no match data comes from GeoNames.

## Wikidata — CC0 1.0
- Applies to: player enrichment (date of birth, country, English name label) joined by Cricsheet `key_cricinfo` = Wikidata property `P2697` (Cricinfo player ID).
- Licence: https://creativecommons.org/publicdomain/zero/1.0/ — access rules: https://www.wikidata.org/wiki/Wikidata:Data_access
- Used by `python -m engine.cli enrich-wikidata`. Only values that exist are used; gaps stay NULL; existing values are never overwritten.
- Photos (property P18) are hosted on Wikimedia Commons. Each file has its own free licence (for example CC BY-SA, CC BY, public domain, GODL-India). KRIKORA stores the file page name, author and licence short name in `players.photo_credit` and shows that credit on the player profile.

## App fonts — SIL Open Font License 1.1
- **Bebas Neue** (display headlines) — Copyright 2019 The Bebas Neue Project Authors (https://github.com/dharmatype/Bebas-Neue), SIL OFL 1.1. File: `android/app/src/main/res/font/bebasneue.ttf`.
- **Barlow** (body text) — Copyright 2017 The Barlow Project Authors (https://github.com/jpt/barlow), SIL OFL 1.1. Files: `barlow_regular.ttf`, `barlow_medium.ttf`, `barlow_semibold.ttf`, `barlow_bold.ttf`.
- Both are bundled in the APK and used for UI text only; no data comes from them.

## Other evaluated sources
- **cricketdata R package `player_meta`**: player profiles scraped from ESPNcricinfo, no open licence from the original source. Not used.
- **Kaggle Cricsheet mirror**: same data as Cricsheet (ODC-By 1.0) plus Kaggle terms. Not needed.
- **OpenCricket API**: proprietary terms (https://opencricketapi.com/terms). Free tier does not include live data or ball-by-ball and does not grant redistribution. Status `RESTRICTED` — no data used.
- **ESPNcricinfo**: ESPN Terms of Use, no open licence. Status `REJECTED` — no data used or scraped.
- **Cricket Database**: licence not verified. Status `REVIEW_REQUIRED` — no data used.
- **KRIKORA Community Scoring**: contributor-entered data, unverified, stored separately.

## Code dependencies (for review)
Backend: FastAPI (MIT), Uvicorn (BSD), SQLAlchemy (MIT), psycopg (LGPL-3.0), pydantic / pydantic-settings (MIT), scikit-learn (BSD-3), NumPy (BSD-3), pytest (MIT), httpx (BSD). All permissive; psycopg LGPL used as an unmodified library.
Android (source only, not yet built): AndroidX / Jetpack Compose / Material 3 (Apache-2.0), Navigation Compose (Apache-2.0), Room (Apache-2.0), DataStore (Apache-2.0), WorkManager (Apache-2.0), Retrofit (Apache-2.0), OkHttp (Apache-2.0), kotlinx.serialization (Apache-2.0).
