# DATA SOURCES

Research date: 15-16 December 2026. Terms change; re-check official pages before each new source approval.
The persistent registry lives in the `data_sources` table (seeded by `engine/sources/registry.py`) and is exposed at `/api/v1/data-sources`.

| Source | Data | Access | Cost | Licence / terms | Verdict |
|---|---|---|---|---|---|
| **Cricsheet** (https://cricsheet.org/) | Ball-by-ball scorecards, results, squads, officials, venues (as registry ids), match metadata | Bulk zip archives of JSON/YAML/CSV/XML, no auth | Free | Match data (JSON/YAML/CSV): **ODC-By 1.0**; XML: CC BY 4.0. Attribution required. Redistribution and commercial use permitted with attribution | **APPROVED** (primary historical source; full `all_json.zip` used) |
| **Cricsheet Register** (https://cricsheet.org/register/) | Stable people and venue identifiers, name variations, ESPNcricinfo/BCCI/Opta/Cricbuzz keys | Downloadable register files | Free | ODC-By 1.0 | **APPROVED** (ingested: 15,688 players, 550 venues, 4,773 aliases; no styles/roles in source) |
| **Historical scorecards 1980+** (https://www.kaggle.com/datasets/bhuvaneshprasad/odi-matches-historical-data-since-1971, mirrored on Hugging Face as `bhuvaneshprasad/odi-cricket-dataset-1971-2014` and `test-cricket-dataset-1877-2014`) | Men's ODI and Test match results, scorecards (batting, bowling, fall of wickets, partnerships), squads, officials; player profiles (DOB, batting/bowling style) | CSV files, no auth | Free | **Apache 2.0** as declared by the dataset publisher; scorecards compiled from public cricket records (ESPNcricinfo) | **APPROVED** (imported 1980 onward, scorecard-only, only where Cricsheet has no match with the same id) |
| **GeoNames** (https://www.geonames.org/) | City names, country names (`cities15000.zip`, `countryInfo.txt`) | Bulk download, no auth | Free | **CC BY 4.0**, attribution required | **APPROVED** (enrichment: venue country from match city) |
| **Wikidata** (https://www.wikidata.org/) | Player date of birth (P569), country (P1532/P27), English name label, Commons photo (P18) | SPARQL endpoint, CC0 | Free | **CC0 1.0** (Commons photos keep their own free licence; author and licence stored per photo) | **APPROVED** (ingested: 7,974 players matched via Cricsheet `key_cricinfo` = Wikidata `P2697`; country 5,865, DOB 7,785, full name 7,960, photo 1,448) |
| **OpenCricket API** (https://opencricketapi.com/) | REST API derived from Cricsheet + ESPN scoreboard | Bearer API key | Free Starter: 1,000 req/month, 12 months, no live, no deliveries. Paid from $14/month | Proprietary; free tier not a redistribution licence | **RESTRICTED** (not used) |
| **ESPNcricinfo public scoreboard** (https://www.espncricinfo.com/) | Live scores, fixtures, results | Undocumented endpoints | Free to browse | ESPN Terms of Use: no open licence | **REJECTED** (never scraped) |
| **cricketdata R package `player_meta`** (https://cran.r-project.org/package=cricketdata) | Player country, DOB, batting/bowling style, role (11,000+ players) | R data package | Free | Data scraped from ESPNcricinfo; no open licence from the original source | **REJECTED** (same reason as ESPNcricinfo) |
| **Kaggle Cricsheet mirror** (https://www.kaggle.com/datasets/veeralakrishna/cricsheet-cricket-match-data) | Copy of Cricsheet archives | Kaggle dataset | Free | Same as Cricsheet (ODC-By 1.0) plus Kaggle terms | **NOT NEEDED** (use Cricsheet directly) |
| **Cricket Database** (https://cricketdatabase.com/) | Claimed results, scorecards, statistics | Unknown | Unknown | Not verified from primary source | **REVIEW_REQUIRED** (must not be ingested) |
| **KRIKORA Community Scoring** (internal) | Matches and deliveries entered by scorers | In-app / API with scorer key | Free | Contributor-entered; labelled COMMUNITY_UNVERIFIED | **APPROVED** (internal, unverified) |
| Other options considered: Sportradar, EntitySport, SportMonks, Roanuz, CricAPI | Commercial feeds | Contracts / paid tiers | $6-$450+/month | Commercial, no free redistribution | Rejected for zero-recurring-cost requirement |

## Cricsheet archives (research result)

Cricsheet publishes 23,560 JSON matches in total (`all_json.zip`, 151 MB). One "All" archive is simpler and more complete than many small archives. Format codes used in the data: `Test`, `ODI`, `ODM` (other one-day), `T20` (T20 internationals), `IT20` (other T20), `MDM` (multi-day).

Downloads page groups (verified 16 Dec 2026, https://cricsheet.org/downloads/):

- **By match type**: all 23,560 (men 18,760, women 4,800), Tests 930, multi-day 2,257, ODIs 3,257, other one-day 2,097, T20Is 5,915, other T20s 320.
- **By club competition** (examples): County Championship 1,483 (`cch`), One-Day Cup (England) 887 (`rlc`), T20 Blast 1,570 (`ntb`), The Hundred 389 (`hnd`), SA20 130, Big Bash 662, Women's Big Bash 562, Women's Premier League 88, Charlotte Edwards Cup 124, Rachael Heyhoe Flint Trophy 189, Women's T20 Blast 112, Women's T20 Challenge 13, Women's Caribbean Premier League 33, Super Smash, CSA T20 Challenge, FairBreak Invitational, etc.
- **By event / year / country / team**: subsets of the same files (no new matches beyond `all_json.zip`).
- **CSV / XML**: experimental mirrors of the same matches (not needed; JSON is the official format).

Cricsheet policy: 388 matches are withheld (Afghanistan men's matches and Afghanistan Premier League). They cannot be obtained from Cricsheet.

Archives used so far: the 14 individual archives plus `all_json.zip`. `all_json.zip` covers every published match, including county, women's domestic and multi-day competitions. Re-import skips unchanged files by checksum, so `all_json.zip` can replace the individual archives in the scheduled refresh.

## Historical scorecards (1980 onward)

Cricsheet has no matches before December 2001 (`cricsheet.org/coverage`). To cover 1980-2001 and the early matches Cricsheet lacks, KRIKORA imports men's ODI and Test scorecards from the community dataset by Bhuvanesh Prasad (Kaggle, mirrored on Hugging Face).

- Command: `python -m engine.cli import-historical [--dry-run] [--limit N]` (`data-engine/engine/ingestion/historical.py`).
- Files are kept in `data/raw/historical/{odi,test}/`: matches, batting card, bowling card, fall-of-wicket card, partnership card and `players_info.csv`.
- Imported: all rows from 1980-01-01 onward whose match id is not already stored from Cricsheet. Result: 3,192 matches (2,325 ODI, 867 Test): 2,409 from 1980 to 2001-12-18 plus 783 Cricsheet gaps after 2001 (mostly abandoned or omitted ODIs/Tests; Cricsheet list entries such as the 2001-12-14 and 2001-12-18 Tests are now present).
- Players match Cricsheet/Wikidata players by ESPNcricinfo id (`players_info.player_object_id` = `key_cricinfo`), never by name. 941 new players were created; 1,354 existing players were enriched (fill-only: DOB, full name, batting/bowling style, country if empty). No duplicate Cricinfo ids.
- Match ids, teams, venues and competitions reuse existing rows where present; new players have `cricsheet_id = NULL` and `data_sources = ["historical_scorecards"]`.
- Data quality: batting and bowling rows, partnerships and wicket rows (from the FOW card) are stored; there are no deliveries. Extras are stored as a single total with wides/no-balls where the source gives them; extras type is not broken down. Many old cards do not list the bowler or fielders for a dismissal; those fields stay empty. 10 warnings (5 matches with unnamed team on some card rows: innings on those rows skipped). 15 innings have batting rows plus extras total that differ from the published total; the published total is stored.
- Licence note: the dataset is declared Apache 2.0 by its publisher. Its scorecards are factual records compiled from public cricket records (ESPNcricinfo); KRIKORA records this provenance in the source registry, the API and the app. Player photos are not taken from this dataset.

## Country metadata (new)

Cricsheet match files have **no country field**. KRIKORA now fills venue country from the match city:

1. **GeoNames** `cities15000.zip` + `countryInfo.txt` (CC BY 4.0): exact city-name match with one country.
2. **Curated cricket override table** (`data-engine/engine/enrichment/countries.py`): about 110 well-known cricket cities/venues whose names are ambiguous or absent in GeoNames (for example London, Colombo, Barbados, Kigali City, Dubai stadiums).

Great Britain venues are labelled **England** (cricket convention); Scotland, Ireland and other venues are labelled by their cricket country. Ambiguous cities without an override stay NULL. No country is guessed.

Command: `python -m engine.cli enrich-countries [--dry-run]` (after a match import).
Country meaning in the app: **host country of the match** (from the venue). Team country for international teams is the team name.

## Cricsheet notes

- Format version at import: JSON data files version 1.3.0.
- Fields available: dates, venue name + registry id, city, teams, toss, outcome, player of match, officials, squads, registry people ids, innings, overs, deliveries (batter, bowler, non-striker, runs, extras, wickets + fielders).
- Not available: player full names/styles/roles/dates of birth (partial via Wikidata later), bowler type (pace/spin), shot/pitch coordinates, live scores.
- The Register has identifiers and name variations only. It includes `key_cricinfo`, which joins to Wikidata property `P2697` (Cricinfo player ID).
- **Wikidata enrichment** (`python -m engine.cli enrich-wikidata`): 15,666 players have a cricinfo key; 7,974 match a Wikidata item. Filled only where a value exists: country 5,865, date of birth 7,785 (day precision or better), English full name 7,960, photo 1,448. Existing values are never overwritten. Photos come from Wikimedia Commons; author and licence are stored in `players.photo_credit` and shown on the profile.

## Research process for new sources
1. Read the source's official licence/terms page (not a blog or README alone).
2. Record every field in the registry (including rate limits, caching, redistribution, commercial use).
3. Mark `APPROVED` only after review; unclear terms stay `REVIEW_REQUIRED` and are not ingested (`IngestionPipeline` refuses non-APPROVED sources).
4. Run `python -m engine.cli coverage` after import to update coverage and gaps.
