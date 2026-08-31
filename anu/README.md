# Rachel — Anu Replication Package

Public replication package for the climate data behind
**climate.heterodata.org** (the `rachel-web` site). It reproduces the site's
90 published series (74 chartable) from public sources only.

## Layout

| Path | What it is |
|---|---|
| `series_registry.json` | Canonical registry: all 90 series with units, coverage, panel, study chain, source URLs/licenses |
| `scripts/` | The study pipeline: 88 L## loaders, 81 P## processors, 12 M## panel merges, 5 V## validators, `utils/` |
| `dpr/` | One Data Provenance Record per published study panel (15) + overview |
| `data/` | Gitignored pipeline output (`raw/`, `processed/`, `merged/`) |
| `requirements.txt` | Python dependencies |

## Architecture (study-based, not per-series)

Rachel's pipeline builds **15 study panels**; every published series is a
true row-partition slice of exactly one panel:

```
L## loaders (data/raw/)  ->  P## processors (data/processed/)  ->  M## merges (data/merged/)
```

The site repo's `tools/build_web_package.py` then slices the merged panels
into the per-series CSV/parquet/XLSX files listed in the registry. Row counts
are asserted to partition each panel exactly (see the deployed
`WEB_MANIFEST.json` validators note).

## Quick start

```bash
cd anu
pip install -r requirements.txt

# example: reproduce the headline temperature ensemble (R001)
python scripts/L01_load_gistemp.py
python scripts/L02_load_noaa_globaltemp.py
python scripts/L03_load_hadcrut5.py
python scripts/L04_load_berkeley_earth.py
python scripts/P01_process_gistemp.py        # ... P02/P03/P04 for the others
python scripts/M01_merge_temp_panel.py       # -> data/merged/STUDY_01_temp_panel.parquet
python scripts/V01_validate_temp.py
```

Every script is self-relative and idempotent; run any subset in any order
after its inputs exist. `run_all.py`-style orchestration lived in the internal
tree; here the study chain per series is listed in `series_registry.json`
(`_studies.<STUDY>.loader_scripts / processor_scripts / merge_scripts`).

## Credentials

87 of the 92 registered sources are key-free. Five need free credentials,
read from environment variables (see `scripts/utils/auth.py`):

| Env var | Source | Signup |
|---|---|---|
| `EARTHDATA_TOKEN` | NASA Earthdata (NSIDC sea ice, MERRA-2, GHRST, MODIS, ...) | https://urs.earthdata.nasa.gov/ |
| `OPENAQ_API_KEY` | OpenAQ v3 air quality | https://docs.openaq.org/ |
| `FIRMS_MAP_KEY` | NASA FIRMS active fires | https://firms.modaps.eosdis.nasa.gov/api/map_key/ |
| `COPERNICUS_CDS_URL`/`_KEY` | Copernicus ERA5-Land | https://cds.climate.copernicus.eu/ |
| (browser guest login) | IIASA SSP database | https://ssp.apps.ece.iiasa.ac.at/ |

A handful of sources serve files through JavaScript pages (ICAP ETS, Global
Carbon Budget, EI Statistical Review, Net Zero Tracker, Sabin litigation, WB
CCKP, CSIRO sea level): the loaders document the manual download step in
their docstrings and the DPRs list them per study.

## Honesty notes

- **R001 NCEP_R1 defect** — the NCEP_R1 member of the temperature ensemble
  ships verbatim at ~-257 vs the degC_anomaly scale (a level/units ingestion
  defect). It is flagged `quality.status = known_issues` in the registry and
  detailed in `dpr/DPR_STUDY_temperature.md`. No correction was applied —
  values are never edited.
- **Water Cycle panel** carries the internal build's QA flag (V10 2026-07-05:
  1 FAIL, 33 WARN) on all its series.
- Missing is missing: when a source download fails or is browser-gated, the
  panel proceeds without that member and the gap is recorded.
- **Round-trip verified (live)**: re-running the R001 chain from today's public
  sources (L01-L04 → P01-P04 → V01_validate_all's merge_temp_panel) reproduced
  the deployed R001 ensemble with NOAA_GlobalTemp and Berkeley_Earth 100% exact,
  HadCRUT5 within 0.0007 degC, GISTEMP 84% exact / max 0.02 degC — the residual
  being the sources' own backward revisions since the deployed build.

Generated 2026-08-26. Data licenses are per-source (see `series_registry.json`
`_studies.*.sources_detail.license` and `dpr/`).
