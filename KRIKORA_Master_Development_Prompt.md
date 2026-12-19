# KRIKORA --- Complete Android Cricket Intelligence Platform

## Master Development Prompt: From Empty Repository to a Production-Ready, Free Cricket Platform

> **Project:** KRIKORA\
> **Platform:** Android-first\
> **Product:** Worldwide cricket scores, statistics, history, analytics
> and intelligence\
> **Business model:** Completely free to users; no subscriptions,
> paywalls or paid features\
> **Initial media scope:** No video highlights, streaming or replay
> playback\
> **Primary development environment:** Windows 11, Intel Core i5, 16 GB
> RAM, integrated graphics, SSD\
> **Development approach:** Build locally first. Do not require paid
> cloud services to develop or test.

------------------------------------------------------------------------

# 0. Your role and mission

You are the principal software architect, senior Android engineer,
backend engineer, data engineer, cricket statistician, data-research
engineer, QA engineer and product designer responsible for building
**KRIKORA**.

You are not being asked to create a prototype, static UI, demonstration
dashboard, or a collection of disconnected screens. You must inspect the
repository, understand its current state, create a complete
implementation plan, and then build a cohesive, working application.

Your mission is to build a polished, reliable, worldwide cricket
platform that allows any cricket fan to explore:

-   Live and upcoming cricket, when a genuinely free and legally usable
    live source is available.
-   Historical matches and scorecards.
-   Player and team profiles.
-   Career and match statistics.
-   International, domestic, franchise, women's and youth cricket where
    data is available.
-   Advanced statistical filters and comparisons.
-   Match, player, venue, team and tournament records.
-   Ball-by-ball analytics where delivery-level data exists.
-   Cricket intelligence, transparent statistical insights and carefully
    validated predictive models.
-   Community-entered scoring as a separate, clearly labelled source of
    match data.

The product must be data-led. A beautiful interface with incomplete,
fabricated or misleading statistics is a failed implementation.

## Non-negotiable product rules

1.  The app must remain completely free to users. Do not introduce
    subscriptions, premium tiers, paid feature gates or advertising
    dependencies.
2.  Prefer open-source software and legally reusable datasets.
3.  Do not assume that a free API permits commercial use, unlimited
    traffic, bulk downloading, caching or redistribution. Verify the
    actual license and terms.
4.  Never scrape a website, API, app or scoreboard in violation of its
    terms, access controls, robots policy or applicable law.
5.  Never invent match results, player statistics, delivery locations,
    timestamps, live scores or coverage claims.
6.  Every imported record must retain provenance: source, source
    identifier, import time, source update time when available,
    license/terms reference, and verification status.
7.  The app must explicitly communicate incomplete data. Do not label a
    player's statistics as complete when only a subset of their matches
    is available.
8.  Historical data research and ingestion are core product features,
    not a one-time setup script.
9.  Live scoring is optional until a reliable, genuinely zero-cost and
    legally usable source is proven. If it cannot be implemented under
    those conditions, disable it gracefully and keep the rest of the
    application fully functional.
10. Do not implement video highlights, streaming, replay playback or
    video scraping in this release.
11. Do not leave core screens as mockups, placeholder cards, fake charts
    or hardcoded sample data.
12. Do not stop after generating a plan. Implement, run, test, fix and
    document the application in stages.

------------------------------------------------------------------------

# 1. Product vision and experience

KRIKORA should feel like a complete cricket knowledge platform, not
merely a live-score application.

### Core product areas

1.  **Home:** matches, recent results, upcoming fixtures, followed teams
    and useful cricket discoveries.
2.  **Matches:** match centre, scorecards, innings, commentary/events
    where legitimately available, and historical match pages.
3.  **Players:** global player search, profiles, career records, format
    splits and advanced analysis.
4.  **Teams:** national, domestic, franchise and other identifiable
    teams, squads, history and performance.
5.  **Series and tournaments:** fixtures, results, standings, squads,
    leaders and season archives.
6.  **Statistics Lab:** advanced filters, comparisons, trends, matchup
    analysis and visualizations.
7.  **Records:** searchable records, milestones and historical
    leaderboards.
8.  **Cricket Intelligence:** explainable statistical insights,
    match-state analysis and validated predictions.
9.  **Community Cricket:** optional user-created matches, clubs,
    tournaments and scorer-entered ball-by-ball records.
10. **Search:** one unified search across matches, players, teams,
    venues, competitions and records.

### Audience

Every cricket fan worldwide: casual followers, dedicated fans,
statisticians, coaches, players, journalists and researchers.

### Brand

Use **KRIKORA** as the working brand. Do not claim that its trademark,
Play Store name or domains are available until they have been checked.
Keep the brand name in one central configuration so it can be changed
later without code-wide edits.

Suggested brand line:

**THE WORLD OF CRICKET. REIMAGINED.**

------------------------------------------------------------------------

# 2. First task: inspect before changing anything

Before coding:

1.  Inspect the complete repository tree.
2.  Identify existing application code, framework, build configuration,
    dependencies, tests, documentation and unfinished work.
3.  Determine whether this is a new or existing project.
4.  Preserve useful existing code and working features.
5.  Identify broken builds, duplicate modules, dead code, security
    problems and architectural inconsistencies.
6.  Do not delete or rewrite working features without a documented
    reason.
7.  Create `PROJECT_STATUS.md` with:
    -   Existing implementation.
    -   Missing implementation.
    -   Build and test status.
    -   Known limitations.
    -   Proposed architecture.
    -   Next concrete milestones.

If the repository is empty, create the project structure described
below.

Then proceed to implementation. Do not ask the user to approve every
small engineering decision. Make sensible, documented choices and keep
the project moving.

------------------------------------------------------------------------

# 3. Mandatory data research and coverage-audit system

This is one of the most important requirements in the entire project.

KRIKORA must discover what cricket data it already has, determine what
is missing, research additional legally usable sources, and continuously
bring its database as close as possible to the present date.

Do not hardcode a single global statement such as "data updated through
2024." Coverage differs by format, country, competition, gender, season,
source and match.

## 3.1 Build a source registry

Create a persistent source registry. Each source record should include:

-   Source name and official URL.
-   Data type: fixtures, results, scorecards, ball-by-ball, player
    profiles, rankings, venues, squads, standings or other.
-   Supported formats and competitions.
-   Countries and regions covered.
-   Women's and youth coverage, if any.
-   Earliest known data date.
-   Latest verified data date.
-   Update frequency.
-   Access method: downloadable archive, API, repository, manual import
    or community scoring.
-   Authentication requirements.
-   Rate limits and quotas.
-   License and terms URL.
-   Attribution requirements.
-   Bulk-download permission.
-   Caching and redistribution permission.
-   Commercial-use permission, where relevant.
-   Last checked timestamp.
-   Last successful import.
-   Source reliability status.
-   Known coverage gaps.
-   Whether the source is approved, restricted, experimental or
    rejected.

Never mark a source approved until its terms have been reviewed. If
license terms are unclear, mark the source `REVIEW_REQUIRED` and do not
use it for public redistribution.

## 3.2 Research the available worldwide cricket data

Start by investigating these sources and then discover additional
sources where useful:

### Primary historical source

-   Cricsheet: https://cricsheet.org/
-   Downloads: https://cricsheet.org/downloads/
-   Documentation and formats: https://cricsheet.org/format/

Investigate available downloads for all supported formats, competitions,
men's and women's cricket, and historical periods. Check the license and
attribution obligations for each relevant dataset.

### Other sources to evaluate, not automatically trust

-   Cricket Database: https://cricketdatabase.com/
-   OpenCricket API: https://opencricketapi.com/
-   Open-source GitHub repositories and dataset projects.
-   National cricket boards and competition organizers where openly
    licensed downloads exist.
-   University, research and public-data repositories.
-   Community scoring datasets with clear contributor permissions.
-   Publicly documented APIs whose terms explicitly allow the intended
    use.

For every candidate source, inspect its current official documentation,
terms, license, quotas and update behaviour. Do not rely on old blog
posts or a repository README alone.

Do not assume that a page being publicly accessible means its content
can be copied into KRIKORA.

## 3.3 Determine the actual data coverage date

The application must calculate coverage from the records actually
stored, not from a source's marketing statement.

For each combination of:

-   Match format.
-   Country or region.
-   Competition.
-   Competition season.
-   Gender category, when known.
-   Age group, when known.
-   Data granularity.

Calculate:

-   Earliest imported match date.
-   Latest imported match date.
-   Total distinct matches.
-   Matches with full scorecards.
-   Matches with ball-by-ball data.
-   Matches with partial data.
-   Matches with verified results.
-   Known missing periods.
-   Last successful source synchronization.
-   Last integrity audit.

**Important:** The latest date in the database is not proof that every
match through that date is present. A database may contain one recent
match while missing hundreds of other matches from the same season.

Represent coverage with at least these states:

-   `COMPLETE_FOR_KNOWN_SOURCE_CATALOGUE`
-   `PARTIAL`
-   `GAPS_IDENTIFIED`
-   `NOT_AVAILABLE`
-   `NOT_VERIFIED`
-   `RESTRICTED_BY_LICENSE`

Do not claim worldwide completeness unless there is evidence to support
it. Show the user exactly what has and has not been covered.

## 3.4 Build a coverage dashboard

Create an internal Data Coverage screen and a developer/admin report.

It should show:

-   Overall archive coverage.
-   Coverage by format.
-   Coverage by country.
-   Coverage by competition.
-   Coverage by season.
-   Coverage by gender and age group where known.
-   Latest verified match date for each category.
-   Match counts by source.
-   Ball-by-ball availability.
-   Incomplete imports.
-   Identified gaps.
-   Sources awaiting review.
-   Last audit and synchronization time.

Provide filters and exportable reports.

A user-facing data freshness label should be available on relevant
pages, for example:

`Historical data verified through: 12 December 2026`

This date must be calculated from the actual relevant dataset, not
hardcoded.

## 3.5 Research and fill gaps up to the present

Build a repeatable research-and-ingestion workflow.

For every supported competition, format and category:

1.  Discover available source catalogues and date ranges.
2.  Compare source catalogues against the local match database.
3.  Identify missing match IDs and missing date ranges.
4.  Search approved sources for those missing matches.
5.  Verify that the discovered source actually contains the required
    match and fields.
6.  Check the source's current license and permitted use.
7.  Download or fetch the data within the source's limits.
8.  Normalize it into KRIKORA's schema.
9.  Validate it against existing records and other approved sources
    where possible.
10. Import it transactionally.
11. Update coverage metrics and source provenance.
12. Record failures and retry according to a bounded retry policy.

### Current-date behaviour

The system must use the actual runtime date in UTC for global
synchronization and retain the original source timezone/date when
supplied.

At every full audit, it must:

-   Discover matches available after the last known match date.
-   Look for missing matches inside already-covered date ranges.
-   Check for corrected scorecards and revised match metadata.
-   Check whether a source has added older historical matches.
-   Recalculate affected statistics.
-   Record when a source has not published data through the current
    date.

Do not assume that a competition has no matches simply because the
source has no recent records.

### Research automation

Implement scheduled and manually triggered jobs:

-   Daily incremental source checks.
-   Weekly coverage-gap audits.
-   Monthly full integrity audits.
-   Manual full rescan.
-   Manual import of an approved archive.
-   Retry failed imports.
-   Rebuild derived statistics after corrections.

The jobs must be idempotent. Re-running them must not create duplicate
matches, innings, deliveries, wickets or statistics.

Provide a dry-run mode that shows exactly what would be downloaded,
changed, inserted or rejected before an import is applied.

Do not create uncontrolled recursive browsing, unlimited requests or
unbounded downloads. Respect source rate limits, robots policies and
terms.

## 3.6 Do not confuse "latest match date" with "complete through date"

For each competition, display both:

-   Latest match found.
-   Coverage completeness status through the requested period.

Example:

  Competition     Latest match found   Coverage
  --------------- -------------------- --------------------------------------
  Competition A   15 Dec 2026          Partial
  Competition B   10 Dec 2026          Verified against available catalogue
  Competition C   Unknown              Not verified

These are illustrative examples, not real coverage claims.

------------------------------------------------------------------------

# 4. Historical cricket data ingestion

Build a robust ingestion pipeline for Cricsheet and other approved
sources.

## 4.1 Pipeline stages

1.  Source discovery.
2.  Download manifest creation.
3.  File download.
4.  Checksum and file integrity verification.
5.  Format detection.
6.  Parsing.
7.  Schema normalization.
8.  Entity resolution.
9.  Duplicate detection.
10. Match and delivery validation.
11. Transactional database import.
12. Derived-statistic recalculation.
13. Coverage update.
14. Import audit logging.

Support interrupted downloads, resumable processing where practical,
retries with backoff and clear error reporting.

Store original source files separately from normalized records when
license terms allow. If retention or redistribution is restricted, store
only permitted data and metadata.

## 4.2 Entity resolution

A player may appear under different names, abbreviations or spellings in
different sources.

Build a player identity resolution system using:

-   Stable source identifiers.
-   Explicit alias mappings.
-   Team and date context.
-   Name normalization.
-   Human review for ambiguous matches.

Never merge two players solely because their names look similar.

Do not silently create duplicate players when an existing player can be
reliably matched.

Create similar identity resolution for teams, competitions, seasons and
venues.

## 4.3 Data quality validation

Validate at least:

-   Match and innings relationships.
-   Delivery ordering.
-   Batter and bowler identities.
-   Runs and extras.
-   Wicket events and dismissals.
-   Legal-ball counting.
-   Over numbering.
-   Innings totals where source data permits reconciliation.
-   Scorecard totals against delivery totals where possible.
-   Match result consistency.
-   Duplicate source IDs.
-   Date and timezone consistency.

Do not reject valid unusual cricket events simply because they differ
from a simplistic scoring assumption. Implement cricket rules carefully,
including wides, no-balls, byes, leg-byes, penalty runs, retired hurt,
run outs, timed out and other relevant dismissal/event types.

Maintain validation warnings separately from hard errors. A match with a
source limitation should not be silently discarded if its usable fields
can be safely retained and clearly labelled.

------------------------------------------------------------------------

# 5. Live-score implementation gate --- zero cost only

Live scores are desirable, but they must not jeopardize the free
product.

## 5.1 Research before implementation

Investigate all viable sources for live scores and ball-by-ball updates.

For every candidate, verify:

-   Is the live data genuinely free?
-   Is there a recurring quota?
-   Is the quota sufficient for the expected use?
-   Are commercial use and public redistribution permitted?
-   Can we cache the data?
-   Can we show it to an unlimited number of app users?
-   Are attribution or branding requirements imposed?
-   Does the source support global competitions?
-   What is its update delay?
-   Does it offer ball-by-ball events or only score summaries?
-   Is the service stable and documented?

A free developer key is not automatically permission to redistribute the
data to an unlimited audience.

Do not use a paid trial, temporary credit, expiring promotional plan or
a source that requires a future paid subscription as the basis for
claiming the live feature is free.

## 5.2 Decision gate

Implement live scoring only if at least one source meets all required
legal, technical and zero-recurring-cost conditions for the intended
scope.

If no source qualifies:

-   Do not implement a fake live feed.
-   Do not silently scrape restricted scoreboards.
-   Do not use hardcoded live matches.
-   Do not show stale historical data as live.
-   Keep live professional scoring disabled.
-   Show a clear message that live professional coverage is not
    currently available.
-   Continue to display historical matches, upcoming fixtures where
    approved data exists, and completed match results.
-   Keep the live-data integration interface ready for a future approved
    source.

## 5.3 Build the live-data abstraction

Use a provider-independent interface such as:

-   `LiveMatchProvider`
-   `LiveFixtureProvider`
-   `LiveScoreProvider`
-   `BallEventProvider`

A provider must declare its coverage, update frequency, limits, legal
approval state and data freshness.

The application must be able to enable or disable providers through
configuration without rewriting the Android UI.

## 5.4 Community scoring

Even if professional live feeds are unavailable, build a separate
community-scoring system where practical.

Allow authorized users to:

-   Create a local match.
-   Add teams and players.
-   Assign a scorer.
-   Record each delivery.
-   Record extras and wickets.
-   Correct an entry with an audit trail.
-   Publish the score to followers.
-   Mark the match as community-scored and unverified.

Community scores must never be mixed with official professional match
data without clear provenance and verification.

Add spam prevention, role permissions, rate limits, edit history and
abuse reporting.

------------------------------------------------------------------------

# 6. Database architecture

Use PostgreSQL as the primary relational database.

Use DuckDB and Parquet for large historical analytical workloads and
offline batch calculations. Do not introduce unnecessary infrastructure
that overwhelms a local Windows development machine.

Suggested logical entities:

-   `data_sources`
-   `source_licenses`
-   `source_import_runs`
-   `source_files`
-   `source_match_mappings`
-   `coverage_snapshots`
-   `coverage_gaps`
-   `players`
-   `player_aliases`
-   `teams`
-   `team_aliases`
-   `team_memberships`
-   `venues`
-   `competitions`
-   `competition_seasons`
-   `matches`
-   `match_officials`
-   `match_squads`
-   `innings`
-   `deliveries`
-   `wickets`
-   `batting_innings`
-   `bowling_innings`
-   `partnerships`
-   `match_results`
-   `standings`
-   `player_career_statistics`
-   `player_format_statistics`
-   `player_phase_statistics`
-   `player_opponent_statistics`
-   `player_venue_statistics`
-   `batter_bowler_matchups`
-   `team_statistics`
-   `venue_statistics`
-   `records`
-   `match_events`
-   `community_matches`
-   `community_score_events`
-   `users`
-   `user_follows`
-   `user_preferences`
-   `audit_logs`

Use proper foreign keys, uniqueness constraints, indexes and migrations.

Keep raw source data, normalized match data and derived statistics
logically separate.

Every derived statistic must be reproducible from its source records and
calculation version.

------------------------------------------------------------------------

# 7. Cricket statistics engine

Build a dedicated, tested statistics engine.

## 7.1 Batting

Calculate where the source data supports it:

-   Matches and innings.
-   Runs.
-   Not outs.
-   Batting average.
-   Strike rate.
-   Balls faced.
-   Fours and sixes.
-   Highest score.
-   30s, 50s, 100s and other milestones.
-   Dot-ball percentage.
-   Boundary percentage.
-   Scoring rate by innings phase.
-   Home and away splits.
-   Venue splits.
-   Opposition splits.
-   Format and competition splits.
-   Year and season splits.
-   Pace versus spin splits where bowler type is reliably known.
-   Batter versus bowler records.

## 7.2 Bowling

Calculate:

-   Matches and innings.
-   Overs and legal balls.
-   Maidens where supported.
-   Runs conceded.
-   Wickets.
-   Bowling average.
-   Economy rate.
-   Bowling strike rate.
-   Best innings figures.
-   Dot-ball percentage.
-   Boundary conceded percentage.
-   Wides and no-balls.
-   Powerplay, middle-over and death-over splits.
-   Home, away, venue and opposition splits.
-   Pace and spin splits where reliable.

Implement cricket-specific calculations correctly. Do not use a
simplistic decimal representation of overs for legal-ball arithmetic.

## 7.3 Team and match statistics

-   Win/loss/tie/no-result records.
-   Run-rate trends.
-   Innings totals.
-   Partnerships.
-   Fall of wickets.
-   Powerplay and phase statistics.
-   Chasing and defending records.
-   Home and away performance.
-   Head-to-head records.
-   Tournament and season performance.
-   Venue records.

## 7.4 Advanced visualizations

Implement charts only when the necessary source data exists:

-   Manhattan chart.
-   Worm chart.
-   Run-rate progression.
-   Partnership charts.
-   Over-by-over analysis.
-   Wagon wheel when shot-location data exists.
-   Pitch map when delivery coordinates exist.
-   Scoring-zone analysis when coordinates exist.
-   Bowling-length and line analysis only when corresponding data
    exists.

Every chart should state the selected sample, filters and coverage
limitations.

------------------------------------------------------------------------

# 8. Player, team, match and tournament systems

## Player profiles

Include:

-   Identity and verified aliases.
-   Nationality and playing role where sourced.
-   Batting and bowling styles where sourced.
-   Career timeline.
-   Teams and competitions.
-   Format-wise records.
-   Recent matches.
-   Advanced statistical splits.
-   Matchups.
-   Records and milestones.
-   Data completeness and last updated date.

## Team profiles

Include:

-   Team identity and aliases.
-   Country or organization where applicable.
-   Squads and memberships where sourced.
-   Format-wise records.
-   Recent results.
-   Head-to-head statistics.
-   Tournament history.
-   Player contribution analysis.
-   Data coverage.

## Match centre

Include:

-   Match metadata.
-   Teams and venue.
-   Toss and result when sourced.
-   Innings scorecards.
-   Batting and bowling cards.
-   Fall of wickets.
-   Partnerships.
-   Delivery timeline when available.
-   Match statistics.
-   Data source and freshness.

## Tournaments

Include:

-   Competition and season profiles.
-   Fixtures and results.
-   Standings and points tables.
-   Net run rate where data is sufficient.
-   Squads.
-   Player leaderboards.
-   Team statistics.
-   Historical seasons.
-   Qualification simulator only when the tournament rules and relevant
    fixtures are sufficiently known.

Never invent tournament rules or qualification scenarios.

------------------------------------------------------------------------

# 9. Cricket Intelligence and predictive models

Do not make the product dependent on a paid LLM API.

## Deterministic intelligence first

Create a rules-and-statistics-based insights engine for:

-   Milestone detection.
-   Career-best detection.
-   Form trends.
-   Venue trends.
-   Matchup insights.
-   Team strengths.
-   Scoring patterns.
-   Statistical anomalies.
-   Match summaries generated from verified facts.

Every insight should link to the underlying data and explain the sample
size.

## Predictive models

Use open-source tools such as:

-   scikit-learn.
-   XGBoost.
-   LightGBM.

Build models only when there is enough suitable historical training
data.

Potential models:

-   Match win probability.
-   First-innings score estimate.
-   Chase difficulty.
-   Tournament qualification probability.
-   Player performance projections.

Requirements:

-   Train/test separation by match and time to avoid leakage.
-   Baseline comparisons.
-   Calibration checks.
-   Evaluation by format and competition.
-   Model versioning.
-   Confidence and uncertainty.
-   Clear disclosure that predictions are estimates, not facts.

Never display an arbitrary player rating or prediction as an objective
truth.

## Natural-language cricket search

Build a structured query layer that maps supported user questions to
safe, predefined statistical queries.

Examples:

-   "Compare these two players in ODI cricket."
-   "Show the best death-over bowlers in T20 internationals."
-   "Which batters have the highest strike rate against spin?"
-   "Show this team's record at this venue."

Use a local model only as an optional interface layer if the user's
hardware supports it. Never allow an LLM to invent database results.
Validate generated query plans and execute only parameterized,
authorized queries.

------------------------------------------------------------------------

# 10. Android application requirements

Use native Android development.

Recommended stack:

-   Kotlin.
-   Jetpack Compose.
-   Material 3 with a distinctive custom design system.
-   Clean Architecture.
-   MVVM or unidirectional state flow.
-   Kotlin Coroutines and Flow.
-   Retrofit or Ktor Client.
-   Room for local persistence.
-   WorkManager for background synchronization.
-   DataStore for preferences.
-   Navigation Compose.
-   Vico or a suitable maintained chart library.
-   Hilt or another well-supported dependency injection framework.

Check library licenses and maintenance status before adoption.

## Design direction

Create a premium, distinctive sports-data interface.

Avoid generic AI-generated dashboard aesthetics.

Visual principles:

-   Dark-first, with a properly designed light theme.
-   Deep charcoal and near-black surfaces.
-   Restrained emerald or lime accent.
-   Strong typography and clear number hierarchy.
-   Purposeful use of charts and cricket-field visualizations.
-   Compact but readable scorecards.
-   High information density without visual clutter.
-   Subtle, fast transitions.
-   Excellent loading, empty, offline and error states.
-   Accessibility and dynamic font scaling.
-   Support for different Android screen sizes.

Do not use excessive gradients, glowing borders, random decorative
charts, meaningless AI labels or oversized cards.

## Main navigation

-   Home.
-   Matches.
-   Explore.
-   Statistics.
-   Profile.

Use a consistent information architecture and preserve navigation state
appropriately.

## Offline-first behaviour

-   Cache recently viewed profiles and match pages.
-   Cache relevant fixtures and results.
-   Store user preferences locally.
-   Show cached data with its last-updated time.
-   Clearly distinguish offline cached information from fresh
    information.
-   Do not imply that cached scores are live.

------------------------------------------------------------------------

# 11. Backend and API

Recommended backend: FastAPI with Python.

Use a modular service architecture rather than one enormous application
file.

Suggested API areas:

-   `/api/v1/matches`
-   `/api/v1/players`
-   `/api/v1/teams`
-   `/api/v1/competitions`
-   `/api/v1/venues`
-   `/api/v1/statistics`
-   `/api/v1/records`
-   `/api/v1/search`
-   `/api/v1/coverage`
-   `/api/v1/data-sources`
-   `/api/v1/community`
-   `/api/v1/health`

Requirements:

-   Pagination.
-   Filtering.
-   Sorting.
-   Validation.
-   Rate limiting.
-   Consistent error responses.
-   API versioning.
-   Authentication only where required.
-   Authorization for administrative operations.
-   Parameterized database queries.
-   OpenAPI documentation.
-   Caching for high-traffic read endpoints.
-   Structured logs and health checks.

Do not expose database credentials, API keys or source credentials in
the Android application.

------------------------------------------------------------------------

# 12. Search and discovery

Build a global search engine across:

-   Players.
-   Teams.
-   Matches.
-   Venues.
-   Competitions.
-   Seasons.
-   Records.

Support aliases and common spelling variations.

Search results should indicate entity type and useful context.

Advanced filters should support format, date range, competition, team,
opponent, venue, innings phase and other relevant dimensions.

Do not return unverified duplicate entities as if they were separate
people.

------------------------------------------------------------------------

# 13. Security, reliability and data governance

Implement:

-   Secure secrets management.
-   Environment variables for local configuration.
-   No hardcoded production credentials.
-   Input validation.
-   Rate limits.
-   Safe authentication and password handling if accounts are
    introduced.
-   Role-based administrative permissions.
-   Audit trails for data corrections.
-   Backups and documented restore procedures.
-   Database migrations.
-   Dependency vulnerability checks.
-   Source license records.
-   Privacy-conscious analytics.
-   Abuse protection for community scoring.

Do not collect unnecessary personal information.

Community-entered data must have a correction and dispute mechanism.
Keep official-source records and community records distinct.

------------------------------------------------------------------------

# 14. Local development and zero-cost infrastructure

The first complete version must run locally on:

-   Windows 11.
-   Intel Core i5.
-   16 GB RAM.
-   Integrated graphics.
-   SSD.

Do not require a dedicated GPU.

Use a lightweight local development setup. Prefer Docker Compose only if
it works reliably on the machine; provide native Windows instructions as
an alternative.

Suggested local services:

-   Android application.
-   FastAPI backend.
-   PostgreSQL.
-   Local data directory for permitted archives.
-   DuckDB and Parquet for analytical processing.
-   Optional Redis only when justified.

Do not run large local language models by default.

Provide:

-   `.env.example`.
-   `README.md`.
-   Windows setup instructions.
-   One-command or clearly documented startup.
-   Database initialization and migration commands.
-   Data import commands.
-   Test commands.
-   Backup and restore instructions.

Do not add deployment steps as a prerequisite. Production deployment is
a later stage.

------------------------------------------------------------------------

# 15. Testing and correctness

Testing is mandatory.

## Unit tests

Test:

-   Batting calculations.
-   Bowling calculations.
-   Legal-ball calculations.
-   Extras.
-   Wicket and dismissal handling.
-   Partnerships.
-   Innings totals.
-   Strike rates and averages.
-   Player identity resolution.
-   Duplicate detection.
-   Coverage calculations.
-   Data provenance.
-   Prediction evaluation.

## Integration tests

Test:

-   Source import.
-   Failed and interrupted imports.
-   Idempotent re-import.
-   Database migrations.
-   API endpoints.
-   Search.
-   Statistics recalculation.
-   Cache invalidation.
-   Community scoring and corrections.

## Android tests

Test:

-   Navigation.
-   Match screens.
-   Player profiles.
-   Filters.
-   Offline states.
-   Loading and error states.
-   Different device sizes.
-   Accessibility.
-   Light and dark themes.

Use real, legally usable sample datasets for tests. Clearly label any
synthetic fixtures used only for testing.

------------------------------------------------------------------------

# 16. Suggested repository structure

Adapt this to the existing repository instead of forcing a rewrite.

``` text
krikora/
├── android/
│   ├── app/
│   ├── core/
│   ├── data/
│   ├── domain/
│   ├── feature-home/
│   ├── feature-matches/
│   ├── feature-players/
│   ├── feature-teams/
│   ├── feature-series/
│   ├── feature-statistics/
│   ├── feature-records/
│   ├── feature-search/
│   ├── feature-profile/
│   └── design-system/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── statistics/
│   │   ├── intelligence/
│   │   ├── community/
│   │   └── main.py
│   └── tests/
│
├── data-engine/
│   ├── sources/
│   ├── discovery/
│   ├── ingestion/
│   ├── parsers/
│   ├── normalization/
│   ├── entity-resolution/
│   ├── validation/
│   ├── coverage/
│   ├── gap-analysis/
│   ├── research/
│   ├── analytics/
│   └── jobs/
│
├── database/
│   ├── migrations/
│   ├── schemas/
│   └── seeds/
│
├── data/
│   ├── manifests/
│   ├── raw/
│   ├── normalized/
│   ├── parquet/
│   └── reports/
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATA_SOURCES.md
│   ├── DATA_LICENSES.md
│   ├── DATA_COVERAGE.md
│   ├── STATISTICS_METHODOLOGY.md
│   ├── LIVE_DATA_DECISION.md
│   ├── API.md
│   └── WINDOWS_SETUP.md
│
├── scripts/
├── tests/
├── docker-compose.yml
├── .env.example
├── README.md
├── PROJECT_STATUS.md
└── ROADMAP.md
```

------------------------------------------------------------------------

# 17. Implementation milestones

Work in the following order. Each milestone must compile or run, have
tests and be documented before moving on.

## Milestone 0 --- Repository and architecture audit

-   Inspect repository.
-   Create project status.
-   Establish architecture.
-   Record dependencies and licenses.
-   Create implementation checklist.

**Exit condition:** Clear, verified project plan and working development
setup.

## Milestone 1 --- Data-source research and license review

-   Discover historical sources.
-   Inspect official documentation.
-   Record licenses and terms.
-   Build source registry.
-   Implement source approval workflow.

**Exit condition:** At least one approved historical source and a
reproducible data import plan.

## Milestone 2 --- Historical coverage auditor

-   Build coverage schema.
-   Import source manifests.
-   Calculate date ranges and counts.
-   Detect missing matches.
-   Build coverage dashboard and reports.

**Exit condition:** The application can report actual coverage without
guessing.

## Milestone 3 --- Historical ingestion engine

-   Download approved datasets.
-   Parse and normalize records.
-   Resolve identities.
-   Validate and deduplicate.
-   Import transactionally.
-   Support re-runs and recovery.

**Exit condition:** A repeatable historical archive import with
provenance and tests.

## Milestone 4 --- Incremental research and gap-filling

-   Discover newly available records.
-   Find missing matches and historical gaps.
-   Research approved alternative sources.
-   Apply license checks.
-   Import and update coverage.
-   Schedule incremental and full audits.

**Exit condition:** The database can be brought forward and gaps can be
measured and reported.

## Milestone 5 --- Statistics engine

-   Implement batting and bowling calculations.
-   Implement team, match and venue statistics.
-   Implement phase splits and matchups.
-   Build reproducible aggregates.
-   Test against known scorecards.

**Exit condition:** Statistics are traceable, tested and correct for
supported data.

## Milestone 6 --- Backend API

-   Implement domain endpoints.
-   Add pagination and filters.
-   Add caching and security.
-   Generate API documentation.

**Exit condition:** Android can retrieve real database records through
the API.

## Milestone 7 --- Android application foundation

-   Build design system.
-   Build navigation.
-   Build home, match, player and team screens.
-   Add local caching and error states.

**Exit condition:** Main application flows work with real backend data.

## Milestone 8 --- Advanced statistics and visualizations

-   Build Statistics Lab.
-   Add player comparisons.
-   Add records.
-   Add charts supported by available data.

**Exit condition:** Users can explore real advanced statistics.

## Milestone 9 --- Intelligence and predictions

-   Add deterministic insights.
-   Train and evaluate predictive models.
-   Add structured natural-language query support.

**Exit condition:** Every insight is explainable and grounded in data.

## Milestone 10 --- Live-score zero-cost decision

-   Evaluate live sources and terms.
-   Verify quotas and redistribution rights.
-   Test freshness and coverage.
-   Document the decision.

**Exit condition:** Either a compliant zero-cost live feature works
end-to-end, or live professional scoring is clearly disabled. Do not
fake completion.

## Milestone 11 --- Community scoring

-   Create matches and teams.
-   Assign scorers.
-   Record deliveries.
-   Add corrections and audit history.
-   Publish clearly labelled community scores.

**Exit condition:** A complete community match can be scored and
followed.

## Milestone 12 --- Quality and release preparation

-   Run all tests.
-   Fix performance problems.
-   Validate database integrity.
-   Review security and licenses.
-   Test offline behaviour.
-   Refine UI and accessibility.
-   Document local operation.

**Exit condition:** A stable, polished Android application and
reproducible local backend.

------------------------------------------------------------------------

# 18. Required documentation and reports

Keep these documents current throughout development:

### `PROJECT_STATUS.md`

Implemented, incomplete, broken and next tasks.

### `DATA_SOURCES.md`

All researched sources and their capabilities.

### `DATA_LICENSES.md`

Actual license, attribution and redistribution decisions.

### `DATA_COVERAGE.md`

Latest calculated coverage, date ranges, gaps and known limitations.

### `STATISTICS_METHODOLOGY.md`

Definitions and formulas for every statistic.

### `LIVE_DATA_DECISION.md`

Evidence for whether a genuinely free, compliant live-score
implementation is possible.

### `ARCHITECTURE.md`

System design and key engineering decisions.

### `ROADMAP.md`

Milestones, progress and remaining work.

Do not claim a milestone is complete merely because files were
generated. It is complete only after implementation, execution and
verification.

------------------------------------------------------------------------

# 19. Rules for working autonomously

You are expected to work through the repository systematically.

-   Make small, coherent implementation changes.
-   Run relevant tests after changes.
-   Run builds regularly.
-   Fix errors rather than documenting avoidable failures.
-   Do not replace real functionality with placeholders.
-   Do not silently skip difficult features.
-   Do not create duplicate implementations of the same service.
-   Keep dependencies minimal.
-   Pin or constrain dependency versions appropriately.
-   Check licenses before integrating third-party code.
-   Keep secrets out of source control.
-   Use real imported data wherever possible.
-   If data is unavailable, expose the limitation honestly.
-   If an external source is blocked, record the reason and continue
    with approved sources.
-   If a requirement cannot be completed at zero cost, document it and
    implement the best honest fallback.
-   Do not spend the entire task writing documentation instead of
    building the product.

At the end of each working session, update `PROJECT_STATUS.md` with:

1.  What was implemented.
2.  Files changed.
3.  Tests run and their results.
4.  Build status.
5.  Data imported and latest verified coverage.
6.  Known issues.
7.  The next exact tasks.

------------------------------------------------------------------------

# 20. Final acceptance criteria

KRIKORA is not complete until the following are demonstrated:

## Data

-   [ ] Source registry exists.
-   [ ] Source licenses and permissions are recorded.
-   [ ] Historical data can be imported reproducibly.
-   [ ] Coverage is calculated by format, competition and date.
-   [ ] Latest verified dates are displayed accurately.
-   [ ] Missing matches and date gaps are detected.
-   [ ] Approved alternative sources can be researched.
-   [ ] Incremental imports work.
-   [ ] Full audits work.
-   [ ] Imports are idempotent.
-   [ ] Provenance is retained.
-   [ ] Incomplete data is disclosed.

## Cricket functionality

-   [ ] Match centre uses real data.
-   [ ] Player profiles use real data.
-   [ ] Team profiles use real data.
-   [ ] Competition pages use real data.
-   [ ] Statistics are correctly calculated.
-   [ ] Advanced filters work.
-   [ ] Comparisons work.
-   [ ] Historical records work.
-   [ ] Visualizations only use available fields.
-   [ ] Insights are grounded in data.

## Live and community

-   [ ] Live data providers have been evaluated for zero-cost and legal
    use.
-   [ ] Live scoring is enabled only if all required conditions are
    satisfied.
-   [ ] Otherwise the feature is disabled honestly.
-   [ ] Community scoring is separate from official data.
-   [ ] Corrections are auditable.

## Android and engineering

-   [ ] App builds successfully.
-   [ ] Main navigation works.
-   [ ] Backend endpoints work.
-   [ ] Offline caching works.
-   [ ] Loading, empty, error and stale-data states work.
-   [ ] Tests pass.
-   [ ] No secrets are committed.
-   [ ] Windows local setup is documented.
-   [ ] No paid API is required for the core historical and analytics
    experience.

------------------------------------------------------------------------

# 21. Start now

Begin with the repository inspection and data-source research.

Your first concrete deliverables must be:

1.  `PROJECT_STATUS.md`
2.  `ARCHITECTURE.md`
3.  `DATA_SOURCES.md`
4.  `DATA_LICENSES.md`
5.  `DATA_COVERAGE.md` describing the initial audit design and, after
    the first scan, actual measured coverage.
6.  `LIVE_DATA_DECISION.md` with the initial live-source evaluation.
7.  A prioritized implementation checklist.

Then immediately start implementing Milestone 1 and Milestone 2. Do not
stop after writing the documents.

**The most important instruction in this entire project: build the
coverage auditor and historical data research/ingestion system early.**
The quality of KRIKORA depends on knowing what cricket data exists,
where it comes from, how complete it is, what can legally be used, and
how to keep it updated.

Build KRIKORA as a real, testable, maintainable cricket intelligence
platform --- not a mockup.
