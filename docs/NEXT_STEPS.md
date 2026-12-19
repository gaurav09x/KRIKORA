# NEXT STEPS

Ordered list of the next useful work.

## 1. Verify the Android app on a phone
- Install `KRIKORA-debug.apk` and open Cricket Universe from Home.
- Check each screen: loading, error, empty and offline states; back stack; dark and
  light theme; font scaling.
- Add Android unit tests for `ExpansionRepository` and the JSON DTOs.
- Set the API address in Profile to the laptop LAN address (`http://<laptop-ip>:8000/`).

## 2. Close the small data gaps
- Import Wikidata enrichment (approved, not done): full names, batting/bowling styles
  for more players, dates of birth.
- Add venue coordinates from a licensed source, then enable map pins in Venue
  Universe.
- Publish at least one community match so the community leaderboards show real rows.

## 3. Prediction Arena
- Only after a licensed fixtures source is found: add fixture ingestion, entries,
  scoring and leaderboard. Keep it free and without betting odds.

## 4. Engineering hygiene
- Create a git repository and commit the expansion work.
- Generate an Alembic migration for `dream_teams`, `dream_team_players`,
  `user_favorites`, `user_challenge_attempts`.
- Add a server-side smoke script that is run in CI.
- Register the Task Scheduler jobs from `scripts/schedule_jobs.ps1`.

## 5. Nice to have
- Player search inside Detective and Dream XI instead of typing IDs.
- Shareable Dream XI links through the existing `/dream-teams/{id}/share`.
- Small charts for DNA compare (radar) drawn with Compose Canvas.
