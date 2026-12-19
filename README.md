# Rachel-web — source for climate.heterodata.org (climate.heterodata.org)

Source for **[climate.heterodata.org (climate.heterodata.org)](https://climate.heterodata.org)** — the climate site: long-run temperature and CO2 panels with a north-star explorer. FastAPI app + Dockerfile + compose; the generated data
package mounts read-only (never ETL on the host). Health endpoint is **count-bearing** — a bare
200 proves nothing; `/healthz` reports mount state + series counts and 503s when the package is
missing.

## Setup

Run everything from the folder you cloned.

1. Install the dependencies: `pip install -r app/requirements.txt`
2. Copy `.env.example` to `.env` and set `RACHEL_DATA_DIR` to the folder holding the generated web
   package (`Rachel_Web_v1.0.0`, from the site's downloads page).
3. Check the setup: `python scripts/check_setup.py` prints `OK` or `MISSING <name>: <how to fix>` for each
   variable and exits 1 if a required one is missing.
4. Start the app (see "Run locally" below).

Host-side paths are resolved in one module, `paths.py` (command line, environment variable, `.env`,
`portable_paths.toml`, then a default inside the repository).

## Run locally

```
# data package from the site's downloads page -> ./data/Rachel_Web_v1.0.0
echo 'RACHEL_DATA_DIR=$PWD/data/Rachel_Web_v1.0.0' > .env
docker compose up -d --build
curl localhost:8101/healthz   # expect: package=mounted series=... (counts, not just 200)
```

Tests: `python -m pytest tests/ -q` (no data mount needed for the structure suite).

License: MIT. See LICENSE. Citation: CITATION.cff.

## Anu replication package

The [`anu/`](anu/) directory contains a complete data-replication package:
`series_registry.json` (the canonical data contract), fetch/process/validate scripts,
and Data Provenance Records. See [`anu/README.md`](anu/README.md) to reproduce the data.
