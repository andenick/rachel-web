# DPR — Climate Projections Panel (STUDY_12_PROJECTIONS)

## What this covers
SSP scenarios + downscaled CMIP6 sample

Published series (8): R062_cmip6_pr_ssp245, R063_cmip6_pr_ssp585, R064_cmip6_tas_ssp245, R065_cmip6_tas_ssp585, R066_cckp_precipitation_historical, R067_cckp_precipitation_ssp126, R068_cckp_precipitation_ssp245, R069_cckp_precipitation_ssp585

## Source
- **IIASA SSP Database — Shared Socioeconomic Pathways** — https://ssp.apps.ece.iiasa.ac.at/ — license: research use with citation; format: xlsx; cadence: static **auth: guest_login**
- **IPCC AR6 Scenario Database (WGIII)** — https://zenodo.org/records/7197970/files/ar6_snapshot_20220915.csv?download=1 — license: research use restricted; format: csv; cadence: updated
- **World Bank Climate Change Knowledge Portal (CCKP)** — https://climateknowledgeportal.worldbank.org/download-data — license: CC BY 4.0; format: csv; cadence: updated_periodic

## Construction method
NEX-GDDP-CMIP6 on AWS S3 (anon); IIASA SSP database; World Bank CCKP country profiles

Pipeline: loaders `L153_load_iiasa_ssp.py`, `L155_load_wb_cckp.py`, `L83_load_ar6_scenarios.py` fetch raw files to `data/raw/`; processors
`P106_process_iiasa_ssp.py`, `P108_process_wb_cckp.py`, `P83_process_ar6_scenarios.py` harmonize them to `data/processed/`; merge script(s) M12_merge_projections_panel.py
build the study panel `data/merged/STUDY_12_projections_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

### Browser-only downloads

Some sources in this study serve their files through JavaScript pages; the loaders fetch what HTTP allows and document the manual step:
- `L155_load_wb_cckp.py`: World Bank CCKP bulk export is browser-gated

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
