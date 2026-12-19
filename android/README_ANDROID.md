# KRIKORA Android app

Native Android app: Kotlin, Jetpack Compose, Material 3, dark-first.
One module (`:app`). Manual dependency injection (`AppContainer`), no Hilt.

> **Build status: NOT COMPILED.** The machine this project was generated on has no JDK, Gradle or Android SDK.
> The source is written to the architecture in `docs/ARCHITECTURE.md`, but it has not been built or run.
> Open `android/` in Android Studio (Ladybug or newer, JDK 17, Android SDK 35) and fix any build errors first.

## Requirements
- Android Studio with JDK 17 and Android SDK Platform 35 (minSdk 26).
- A running KRIKORA API. The default base URL is `https://boat-pregnancy-style-scanners.trycloudflare.com/` (this PC on the local Wi-Fi; use `http://10.0.2.2:8000/` on an Android emulator).
  If the PC's IP changes, set it in **Profile → Server** to `http://<PC-LAN-IP>:8000/`.
- Cleartext HTTP is enabled in the manifest for local development only. Use HTTPS in production and remove `usesCleartextTraffic`.

## Build and run
1. Open the `android` folder in Android Studio and let Gradle sync.
   (No Gradle wrapper JAR is included; Android Studio creates it, or run `gradle wrapper --gradle-version 8.9` with a local Gradle.)
2. Start the API on the PC: `.\scripts\start_api.ps1`.
3. Run the `app` configuration on an emulator or device.

Command line, once the wrapper exists:
```
./gradlew :app:assembleDebug
./gradlew :app:installDebug
```

## Structure
```
app/src/main/java/com/krikora/app/
  KrikoraApp.kt            Application: builds AppContainer, schedules WorkManager sync
  MainActivity.kt          Single activity, Compose content, theme mode from DataStore
  core/AppConfig.kt        Brand name, tagline, default URL (single place)
  core/AppContainer.kt     Manual DI (Json, Room, DataStore, Retrofit, repository)
  core/network/            Retrofit API interface, DTOs (kotlinx.serialization), ApiProvider
  core/db/Cache.kt         Room offline cache (JSON payload per request key)
  core/prefs/              DataStore: theme, server URL, followed teams/players
  core/sync/SyncWorker.kt  WorkManager periodic cache refresh (6 hours) + one-time sync
  data/CricketRepository.kt Network-first with cache fallback (offline label)
  ui/theme/Theme.kt        "Floodlit scorebook" Material 3 palette (pitch green, lime signal, chalk ink), dark + light; Bebas Neue display + Barlow body fonts (OFL, in res/font)
  ui/components/           Shared UI: cards, pills, states, freshness, live-disabled card, match card
  ui/KrikoraRoot.kt        Scaffold + bottom navigation (Home, Matches, Explore, Statistics, Profile)
  ui/Format.kt, Errors.kt  Formatting helpers and user-facing error messages
  feature/home             Home: freshness, coverage summary, live-disabled notice, latest matches
  feature/matches          Matches list (country, format, gender filters loaded from /matches/options, sort, paging) + Match Centre (scorecard, Manhattan chart, provenance)
  feature/explore          Global search + browse players, teams, competitions
  feature/player           Player profile: photo or initials, full name, country flag, date of birth (Wikidata), follow, career by format, filtered stats, splits, recent form, coverage. Player/team/competition icons and country flags in Explore and Competition screens
  feature/team             Team profile: follow, record, top contributors, head-to-head, recent matches
  feature/competition      Competition: seasons, points table/NRR (limited overs) or honest reason
  feature/statistics       Players (filters and phases), records by match category, plus two-player comparison
  feature/coverage         Coverage overview, format table, gaps and limits, live status
  feature/community        Community matches list, new-match form, unverified scorecard, ball-by-ball scoring, corrections, publish, complete
  feature/intelligence     Grounded questions with example queries, leader/compare results, T20 chase estimate
  feature/profile          Theme, server URL, offline sync, follows, about, licences, disclaimer
```

## Deliberate choices
- **No live scores**: Home and Profile explain that live scoring is disabled. Nothing historical is labelled live.
- **Honest labels**: every match shows type/gender pills; community matches always carry `COMMUNITY · UNVERIFIED`.
- **Offline first**: list/detail payloads are cached in Room; when a request fails the saved copy is shown with an offline banner and timestamp.
- **No invented fields**: batting/bowling style, role, country splits, pace/spin and shot maps are not shown because the source lacks them.
- **Brand in one place**: `AppConfig` and `res/values/strings.xml`.
- **Search and icons**: Material icons core only; custom Compose `Canvas` Manhattan chart (no extra chart dependency).

## Known gaps (roadmap)
- UI behaviour of the Intelligence and community scoring screens was not verified on a device yet.
- Material 3 dynamic colour / custom typography assets (system font is used).
- Instrumented tests and UI screenshots.
