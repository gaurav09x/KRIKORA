# DATA COVERAGE

Calculated by the coverage auditor on 16 December 2026 from stored records and imported archive catalogues. Updated after the historical scorecards import (run 9).
Raw exports: `data/reports/coverage_summary.json`, `coverage_snapshots.json`, `coverage_by_competition.csv`, `coverage_by_season.csv`, `coverage_gaps.csv`.
Live view: `GET /api/v1/coverage`, `/api/v1/coverage/freshness`, `/api/v1/coverage/gaps`.

> Coverage is calculated, never hardcoded. A latest match date does **not** prove every match through that date is present.

## Overall

| Metric | Value |
|---|---|
| Status | `GAPS_IDENTIFIED` |
| Total matches | 26,797 |
| Matches with full scorecard (ball-by-ball) | 23,605 (Cricsheet) |
| Matches with scorecard only (no ball-by-ball) | 3,192 (historical scorecards, 1980 onward) |
| Matches with partial data | 3,192 |
| Matches verified against source | 26,797 |
| Earliest match date | 1980-01-04 |
| Latest match date | 2026-12-14 |
| Verified freshness label (API) | "Historical data verified through: 14 December 2026" |
| Gaps recorded | 171 (107 `MISSING_MATCH_NUMBER`, 64 `DATE_GAP`, all inside Cricsheet league/domestic seasons) |
| Last successful import | 2026-12-16 (Cricsheet `all_json.zip`, run 5; historical scorecards, run 9; register run 6) |

## Imported archive

Cricsheet publishes all matches in one archive, `all_json.zip` (23,560 matches listed; 23,605 stored because the archive overlaps the 14 earlier archives). It was imported on top of the earlier 14 archives: 7,657 new matches, 5,657,574 new deliveries, 0 rejected, 613 warnings; unchanged files were skipped by checksum.

`DEFAULT_ARCHIVES` in the daily refresh job is now `["all_json.zip"]`, so new Cricsheet matches of every format and competition arrive in one file.

New content from the full archive: County Championship (1,483), One-Day Cup (England, 887), One-Day Cup (Australia, 127), The Hundred (389), SA20, Super Smash, CSA T20 Challenge, Sheffield Shield and other multi-day competitions, women's domestic competitions (Charlotte Edwards Cup, Rachael Heyhoe Flint Trophy, ECB Women's One-Day Cup, Women's Cricket Super League, Women's T20 Blast, Women's T20 Challenge, Women's Caribbean Premier League), and associate-nation T20 and one-day matches.

## By format

| Format code | App label | Matches | Earliest | Latest | Coverage status | Gaps |
|---|---|---|---|---|---|---|
| Test | Test | 1,799 | 1980-01-04 | 2026-12-09 | `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` (Cricsheet catalogue; 710 historical scorecard-only Tests from 1980-2001 plus 157 Cricsheet gaps) | 0 |
| ODI | ODI | 5,593 | 1980-01-14 | 2026-12-14 | `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` (Cricsheet catalogue; 1,699 historical scorecard-only ODIs from 1980-2001 plus 626 Cricsheet gaps) | 0 |
| T20 | T20I | 14,728 | 2005-02-17 | 2026-12-14 | `GAPS_IDENTIFIED` (inside league seasons) | 0 format-level |
| IT20 | T20 (other) | 320 | 2010-06-04 | 2024-05-26 | `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` | 0 |
| MDM | Multi-day | 2,260 | 2006-12-05 | 2026-12-07 | `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` | 0 |
| ODM | One-day (other) | 2,097 | 2010-05-28 | 2026-11-16 | `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` | 0 |

"Complete for known source catalogue" means: every match listed in the README catalogue of the imported Cricsheet archive is stored. It does **not** mean worldwide completeness of cricket.

## Historical scorecards (1980 onward, scorecard-only)

Source: community dataset by Bhuvanesh Prasad (Kaggle / Hugging Face, declared Apache 2.0), imported with `python -m engine.cli import-historical`. Cricsheet has no matches before December 2001.

- 3,192 matches added: 2,325 ODI and 867 Test. 2,409 are from 1980-01-01 to 2001-12-18 (1,699 ODI, 710 Test); 783 fill Cricsheet gaps after 2001 (626 ODI, 157 Test), including abandoned matches and the 2001-12-14 and 2001-12-18 Tests that Cricsheet lists as missing.
- Per-format totals in the table above combine both sources: Test 932 Cricsheet + 867 historical; ODI 3,268 Cricsheet + 2,325 historical.
- 7,709 innings, 70,625 batting innings, 43,939 bowling innings, 63,064 partnerships, 59,153 wicket rows. No deliveries.
- 941 new players created; 1,354 existing Cricsheet players enriched (fill-only). Players matched by ESPNcricinfo id, never by name. 16,629 players in total.
- 10 warnings: 5 matches have card rows with an empty team name; those innings are skipped. 15 innings have batting rows plus extras that differ from the published team total; the published total is stored.
- Balls faced are missing on some old cards (for example about 2,400 of Kapil Dev's Test balls faced). Strike rates for those players are based only on recorded balls and can be overstated. No ball or strike-rate figure is estimated.
- Not covered by this source: women's matches, T20, domestic cricket before 2002, and any match after December 2023. The last imported historical match is 2023-11-10 (ODI) / 2023-06-14 (Test).
- These matches count as `matches_partial` and `matches_with_ball_by_ball = 0`; they do not create `NO_BALL_BY_BALL` gap records because the source does not publish ball-by-ball data.

## By gender

| Gender | Matches | Latest | Status |
|---|---|---|---|
| Male | 21,991 (Cricsheet 18,799 + historical scorecards 3,192) | 2026-12-14 | `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` (Cricsheet catalogue) |
| Female | 4,806 | 2026-12-12 | `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` |

Breakdown by format: Test 907 men / 25 women; ODI 2,648 men / 620 women; T20I 11,004 men / 3,724 women; other T20 240 men / 80 women; multi-day 2,260 men; other one-day 1,740 men / 357 women.

## By country

Country is the **host country of the match**, derived from the venue city:

- GeoNames `cities15000` + `countryInfo.txt` (CC BY 4.0) for exact, unambiguous city names.
- Curated cricket venue table (`data-engine/engine/enrichment/countries.py`) for about 140 ambiguous or missing cricket cities/venues.
- Great Britain venues are labelled England (cricket convention); Scotland, Ireland, Wales grounds in the English county structure follow the same rule.

Result: 550 of 550 venues have a country; 90 countries appear in stored matches. Top hosts: England 5,809, India 2,662, Australia 2,188, New Zealand 1,314, South Africa 1,242, Sri Lanka 1,110, United Arab Emirates 1,080.

International teams also have `country` = team name (110 teams). Club teams keep country NULL.
The coverage snapshot `COUNTRY` scope still reports `NOT_AVAILABLE` because Cricsheet match files themselves have no country field; the app filter uses the enriched venue country instead.

## By competition (highlights)

- Competitions tracked: 1,136 (Cricsheet uses fine-grained event names, including each bilateral tour/series).
- County Championship: 1,483 matches (England, multi-day).
- One-Day Cup (England): 887; T20 Blast: 1,570; The Hundred: 389.
- Leagues: Indian Premier League, Big Bash League, Women's Big Bash League, Pakistan Super League, Caribbean Premier League, Bangladesh Premier League, International League T20, Major League Cricket, Lanka Premier League, Women's Premier League, SA20, Super Smash, CSA T20 Challenge.
- Use `GET /api/v1/competitions` and `data/reports/coverage_by_competition.csv` for the full list.

## Gaps identified (all inside league/domestic seasons)

171 gaps: 107 missing match numbers and 64 date gaps. Examples: Plunket Shield 16, Cricket Ireland Inter-Provincial Twenty20 Trophy 13, Sheffield Shield 12, Women's Big Bash League 11, Cricket Ireland Inter-Provincial Limited Over Cup 11, Caribbean Premier League 9, Indian Premier League 8, Bangladesh Premier League 8, Super Smash 7, Pakistan Super League 6, The Marsh Cup 6, Rachael Heyhoe Flint Trophy 6, County Championship 6.

These are signals for manual checking (abandoned matches without a ball bowled, numbering changes, rain-affected gaps, or matches not published by the source). They are not silently ignored and not "fixed" by guessing. Full list: `data/reports/coverage_gaps.csv`.

## Register enrichment (Cricsheet Register, ODC-By 1.0)

- People: 19,063 rows processed, 15,688 players matched by Cricsheet id (4,321 newly enriched in run 6). External identifiers (ESPNcricinfo, CricketArchive, Big Bash, Pulse, BCCI, Cricbuzz and others) are stored in `identifier_sources`. 1,041 new name variations were added as verified aliases (4,773 aliases total).
- Venues: 550 of 550 stored venues matched; 148 newly enriched. 48 register venues have no stored match yet and were not created.
- Unmatched register rows (3,375 people: officials and players not in the stored archives) were **not** created as players.
- Register files are downloaded to `data/raw/register/` and recorded in `source_files` and `source_import_runs` (run type `REGISTER`).

## Wikidata player enrichment (CC0 1.0; photos via Wikimedia Commons)

Command: `python -m engine.cli enrich-wikidata [--dry-run] [--limit N]`. Joins `identifier_sources["key_cricinfo"]` to Wikidata property P2697 (Cricinfo player ID) in batches of 300.

| Field | Source property | Players filled |
|---|---|---|
| Country | P1532 (country for sport), else P27 (citizenship) | 5,865 |
| Date of birth | P569, day precision or better only | 7,785 |
| Full name | English item label | 7,960 |
| Photo + credit | P18 image on Wikimedia Commons + author/licence from Commons | 1,448 |

- 15,666 players have a cricinfo key; 7,974 match a Wikidata item (53 batches, 0 errors, run 7, 294 s).
- Values are filled only when the Wikidata item has them. Existing values are never overwritten. A second run fills nothing twice.
- Photo credit text is stored in `players.photo_credit` and shown on the profile. 1,448 of 1,448 photos have a credit.
- Schema: `players.full_name`, `players.photo_url`, `players.photo_credit` (migration `database/migrations/0002_player_wikidata_fields.sql`).

## Known data limitations

- **Country / home-away**: venue country is derived (GeoNames + curated table), not published by Cricsheet. Home/away splits are still not shown because the source has no home team flag.
- **Player profile fields**: Wikidata fills country, date of birth, full name and photo where an item exists (about half of stored players). Batting/bowling styles and playing roles are not filled because they are not consistently present in Wikidata; fields stay null.
- **Bowler type (pace/spin)**: not in source. Pace/spin splits are not shown; the query layer refuses such questions.
- **Coordinates**: no shot/pitch data → no wagon wheel, pitch map or zones.
- **Afghanistan men / Afghanistan Premier League**: withheld by Cricsheet (source policy, 388 matches).
- **Not covered by Cricsheet**: some domestic competitions (for example Ranji Trophy, Big Bash domestic One-Day Cup beyond what Cricsheet lists), youth cricket, and most club cricket. These are not available from any approved source.
- **Counts**: deliveries 11,877,036 (Cricsheet only); players 16,629; teams 407; venues 731; competitions 1,747; batting innings 517,559; bowling innings 352,435; wickets 423,428. The 3,192 historical scorecard-only matches have no deliveries.

## Coverage status definitions

| Status | Meaning |
|---|---|
| `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE` | Every match in the imported source catalogue for this scope is stored, no gaps detected. |
| `PARTIAL` | Data stored, but no catalogue evidence covers the whole scope. |
| `GAPS_IDENTIFIED` | Catalogue-missing matches, match-number holes, date gaps or missing ball-by-ball found. |
| `NOT_AVAILABLE` | No records (or required dimension not in source, e.g. country in the raw Cricsheet file). |
| `NOT_VERIFIED` | Stored but not verified against a catalogue/source. |
| `RESTRICTED_BY_LICENSE` | Source exists but licence does not permit use. |
