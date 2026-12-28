# Contributing to KRIKORA

Thanks for your interest. Bug reports, fixes, docs and data-engine improvements are welcome.

## How to start

1. Open an issue first for a big change, so we agree on the approach.
2. Fork the repo and create a branch from `main` (for example `fix/match-filter`).
3. Make your change and keep it small and focused.
4. Run the tests (see below).
5. Open a pull request. Describe what changed and why.

## Run the tests

Python 3.11+ is needed. The tests use a temporary SQLite database and synthetic fixtures. No database setup or API key is needed.

```bash
python -m pip install -r requirements.txt
python -m pytest
```

The same command runs in CI on every pull request.

## Run the API locally

See `docs/WINDOWS_SETUP.md` and the Quick start in `README.md`.
Copy `.env.example` to `.env` and adjust it. Never commit `.env` or API keys.

## Code style

- Keep the existing style of the file you edit.
- Backend and data engine: Python, FastAPI, SQLAlchemy.
- Android: Kotlin, Jetpack Compose.
- Use short, clear comments only where the code is not obvious.

## Data and licences

- Cricsheet data is ODC-By 1.0. Keep the attribution text in `docs/DATA_LICENSES.md` and in API responses.
- Do not add data with a licence that forbids redistribution.
- Do not invent data. If a value is missing, return `null` or say it is not available.

## Pull request checks

- `python -m pytest` passes.
- No secrets in the diff.
- Docs are updated when behaviour changes.

By contributing, you agree that your work is licensed under the Apache License 2.0 (`LICENSE`).
