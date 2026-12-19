# KNOWN LIMITATIONS

Honest list for the expansion features. Each item states what is missing and what the
app shows instead.

## Data limits

- **No ball-by-ball before 2002.** Phase splits, style matchups, batter-vs-bowler
  matchups and the delivery explorer return nothing for earlier innings.
  `/innings/{id}/deliveries` returns `available: false` with the reason.
- **Bowling style is known for about 2,004 players; batting style for about 2,252.**
  Unknown styles are shown as "unknown" and DNA style matchups list only rows that
  pass the minimum-ball rule.
- **No home/away flag** in the source. Country is the host country. No home/away
  splits.
- **Venue coordinates are not stored.** Venue Universe returns a coordinates note and
  no map pin.
- **Atlas coordinates are country centres**, not venue locations.
- **Domestic T20 samples are thin** for some competitions. Small samples are flagged
  by the sample flags in rarity, matchups and investigations.
- **Community database has 1 unpublished match and 0 published matches.**
  Community leaderboards are empty and say so.
- **Daily briefing for a date with no match** returns 0 results (for example
  2026-12-16). Dates with stored matches (for example 2026-12-13) return results.
- **Graph neighbour lists are capped** (default 25, max 100). `truncated: true` says
  the list was cut.
- **Player timeline limit** defaults to 60 innings rows.

## Feature limits

- **Prediction Arena is closed.** `BLOCKED_BY_DATA`: no licensed fixtures source.
  Status and rules only; leaderboard is empty.
- **Era comparison is descriptive.** It compares stored career totals and does not
  claim cross-era equivalence.
- **Simulation is hypothetical.** It uses the stored empirical ball distribution and
  a fixed seed. It does not use pitch, weather, players or innings context. A format
  needs at least 1,000 legal balls.
- **Dream XI does not simulate a match.** It checks balance and shows career totals.
  It is user content.
- **Upcoming matches are not available.** Briefing returns `available: false` with
  the reason.
- **Shadow-banned / deleted community content** is outside the leaderboard scope.
- **No account system.** `owner_key` is "local" on the device. User content is not
  synced between devices.
- **Investigation inputs are IDs.** The app does not include a player/team picker
  inside the Detective screen; use Explore to find an ID.

## Platform limits

- **Android UI is not device-verified.** No Android device or emulator is attached to
  this machine. The APK builds; screens were not looked at on a device.
- **No Android unit tests.**
- **Windows Task Scheduler jobs are not registered** on this machine.
- **No git repository** in the workspace, so changes are uncommitted files.
