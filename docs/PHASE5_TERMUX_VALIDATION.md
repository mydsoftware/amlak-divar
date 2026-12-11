# Phase 5 — Termux and real-data validation

## What CI can verify

The automated test suite validates Python module compilation, Termux shell syntax,
the SQLite-backed monitor and map logic, and the mobile dashboard HTTP endpoints
(`/`, `/map`, `/alerts`, and `/export.csv`). The mobile dashboard smoke test
binds only to an ephemeral loopback port and uses a temporary database path.

These checks do **not** prove that Divar's live API is reachable from a particular
phone/network, nor do they replace an on-device Termux run.

## On-device acceptance procedure

Run these commands in Termux from the repository directory:

```bash
git pull origin main
bash install_termux.sh
python termux_healthcheck.py
python -m unittest discover -s tests -v
```

Start the dashboard in one Termux session:

```bash
bash run_dashboard_termux.sh
```

Open these URLs in the browser on the same phone:

- `http://127.0.0.1:8765/`
- `http://127.0.0.1:8765/map`
- `http://127.0.0.1:8765/alerts`
- `http://127.0.0.1:8765/export.csv`

Expected results: dashboard, map, and alerts return HTML; CSV downloads as UTF-8
with BOM. An empty database should show empty-state messages rather than crash.

## Live extraction and monitoring acceptance

Use the interactive extraction menu with a small quota first (for example, 3–5
listings per category). Confirm that records appear in `data/amlak.sqlite3`
and `output/dezful_amlak.xlsx`. Do not run concurrent scraper instances.

Then schedule listing monitoring from `python automation_manager.py` (option 10)
and start `python automation_engine.py worker`. The first monitoring cycle creates
a baseline; new-listing and price-change alerts are expected only after a later
observation. Do not treat a baseline-only run as a failure.

## Evidence required to close Phase 5

Phase 5 is accepted only after the phone run confirms:

1. health check exits with code 0;
2. the full unit test command exits with code 0;
3. all four dashboard URLs work on the phone;
4. a small live extraction writes records and an Excel export;
5. the monitor worker completes a cycle and stores its report.

Attach the terminal output (and, if possible, screenshots of the dashboard and
alerts) to the project conversation. Do not share private listing contact details.
