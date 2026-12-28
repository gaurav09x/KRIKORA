# Security Policy

## Report a vulnerability

Please do not open a public issue for a security problem.

Use GitHub **Security → Report a vulnerability** on this repo (private advisory).
Include:

- what is affected,
- steps to reproduce,
- what an attacker could do.

You can expect a first reply within 7 days.

## Scope

This repository holds the public code, tests and docs. The public server,
its database and its API keys are managed separately.

Never put real keys, tokens, passwords or `.env` files in a commit, an issue
or a pull request. `LIVE_PROVIDER` keys (`CRICKETDATA_API_KEY`, `SPORTMONKS_API_KEY`)
and `ADMIN_TOKEN` are the main ones.

## Supported version

Fixes go to the `main` branch.
