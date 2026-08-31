# DPR — Tropical Cyclones Panel (STUDY_10_TROPICAL_CYCLONES)

## What this covers
Storm-level table + seasonal/basin aggregates (ACE, PDI, named-storm count)

Published series (4): R054_cyclones_seasonal_hurdat2, R055_cyclones_seasonal_ibtracs, R056_cyclones_storm_hurdat2, R057_cyclones_storm_ibtracs

## Source
- **IBTrACS v4 — all storms all basins** — https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.ALL.list.v04r01.csv — license: public domain; format: csv; cadence: quarterly
- **NOAA HURDAT2 — Atlantic Hurricane Best Track Database** — https://www.nhc.noaa.gov/data/hurdat/hurdat2-1851-2025-02272026.txt — license: US Government Public Domain; format: txt; cadence: annual

## Construction method
IBTrACS as canonical; HURDAT2 for US Atlantic cross-check

Pipeline: loaders `L66_load_hurdat2.py`, `L90_load_ibtracs.py` fetch raw files to `data/raw/`; processors
`P66_process_hurdat2.py`, `P90_process_ibtracs.py` harmonize them to `data/processed/`; merge script(s) M10_merge_cyclones_panel.py
build the study panel `data/merged/STUDY_10_cyclones_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
