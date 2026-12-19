# DATA SOURCE REGISTER

One row per source used by KRIKORA. No paid APIs, no scraping of sites that forbid it.
Existing details are in `docs/DATA_SOURCES.md` and `docs/DATA_LICENSES.md`.

| Source | What it gives | Licence / status | Used by |
|---|---|---|---|
| Cricsheet ball-by-ball archives (`all_json.zip` and competition archives) | Matches, innings, deliveries, wickets, players, teams, venues | Open data, CC BY 3.0 (attribution required) | Official match data, DNA, simulation, archaeology, venues, graph, atlas |
| Cricsheet Register | Player names, identifiers, name variations | Open data (see DATA_LICENSES.md) | Player identity, aliases |
| GeoNames + curated venue table | Venue city/country mapping | CC BY (GeoNames) | Country field, atlas |
| Wikidata (approved, not yet imported) | Player full names, styles, roles, dates of birth | CC0 | Not used in this session |
| KRIKORA knowledge bank (bundled JSON) | Rules, field positions, bowling and batting entries, challenge questions | Project content, written for KRIKORA | `/knowledge/*`, daily knowledge challenge |
| KRIKORA anomaly rules | Statistical discovery rules | Project code | `/discoveries` |
| User input (Dream XI, favourites, simulation inputs, tournament teams) | User content | Stored locally / in user tables | Dream XI, favourites, simulations |

## Explicitly not used

- No live scoring feed (no free, legally redistributable live source was found).
- No betting odds or betting data.
- No paid cricket API.
- No fixtures feed, so the Prediction Arena stays closed.
- No video, highlights or replay.

## Attribution rules

- Cricsheet attribution is shown in the app's coverage and data-source surfaces.
- Derived pages carry the `coverage` block with source list and record type.
