# DPR — Sea Level Composite (STUDY_03_SEA_LEVEL)

## What this covers
Tide gauge panel + global mean SL altimetry

Published series (1): R020_global_mean_sea_level

## Source
- **NASA Sea Level Change Portal — Global Mean Sea Level (altimetry)** — https://podaac.jpl.nasa.gov/dataset/JASON_CS_S6A_L2_ALT_LR_STD_OST_NRT_F — license: public domain; format: csv; cadence: monthly **auth: earthdata**
- **PSMSL — Permanent Service for Mean Sea Level (global tide gauges)** — https://psmsl.org/data/obtaining/rlr.monthly.data/rlr_monthly.zip — license: CC BY; format: csv; cadence: monthly
- **CSIRO/ACECRC Altimetry Sea Level Fields + GMSL** — https://www.cmar.csiro.au/sealevel/sl_data_cmar.html — license: free for research with attribution; format: netcdf; cadence: monthly

## Construction method
Separate panels for tide-gauge (station-level) vs altimetry (GMSL); reconcile post-1992 overlap

Pipeline: loaders `L21_load_nasa_gmsl.py`, `L22_load_csiro_sl.py` fetch raw files to `data/raw/`; processors
`P21_process_nasa_gmsl.py`, `P22_process_csiro_sl.py` harmonize them to `data/processed/`; merge script(s) M03_merge_sea_level_panel.py
build the study panel `data/merged/STUDY_03_sea_level_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

### Browser-only downloads

Some sources in this study serve their files through JavaScript pages; the loaders fetch what HTTP allows and document the manual step:
- `L22_load_csiro_sl.py`: CSIRO sea-level CSV is served via a JS-driven page

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
