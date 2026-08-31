# Reproducing Rachel Data

All scripts are self-relative: they resolve paths from their own location and
write under `anu/data/` (`raw/` -> `processed/` -> `merged/`), plus `anu/output/`
for validator reports. Run any subset; each is idempotent.

## Run order per study

`series_registry.json` → `_studies` maps every published study to its exact
chain, e.g. for the headline temperature ensemble (R001):

```
L01, L02, L03, L04 (+L42/L43/L45/L142/L145 for the extended members)
P01, P02, P03, P04 (+P42/P43/P45/P96/P99)
M01  ->  data/merged/STUDY_01_temp_panel.parquet
V01_validate_temp.py
```

## Source registry

`utils/sources.py` is the single source of truth for all 92 source URLs,
licenses, formats, cadence and auth requirements. Loader `L##` scripts each
reference one `SOURCE_ID` from it.

## Credentials

See `utils/auth.py` docstring and the package README — five free-credential
sources; everything else is a plain public download.

## Browser-only downloads

Some sources (ICAP ETS, GCP Carbon Budget, EI Statistical Review, Net Zero
Tracker, Sabin litigation export, WB CCKP bulk, CSIRO sea level) serve files
through JavaScript pages. The corresponding loaders fetch what plain HTTP
allows and print the manual step; the per-study DPRs list them.

## What you get

`data/merged/*.parquet` — the 15 study panels. Slice per the registry's
per-series `value_columns` / `group_column` to reproduce the site's
per-series downloads (the site builder asserts these partition each panel
exactly).
