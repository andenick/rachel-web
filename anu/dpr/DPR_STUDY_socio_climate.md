# DPR — Socio-Climate Vulnerability Panel (STUDY_16_SOCIO_CLIMATE)

## What this covers
Country vulnerability + climate-attributed health/displacement + opinion

Published series (5): R086_socio_disaster_event, R087_socio_forest_structure, R088_socio_land_cover_fraction, R089_socio_opinion_survey, R090_socio_vegetation_index

## Source
- **ND-GAIN Country Index (Notre Dame Global Adaptation Initiative)** — https://gain.nd.edu/assets/647440/ndgain_countryindex_2026.zip — license: CC BY; format: csv; cadence: annual
- **Lancet Countdown on Health and Climate Change** — https://lancetcountdown.org/explore-our-data/ — license: CC BY (non-commercial research); format: xlsx; cadence: annual
- **Yale Climate Opinion Maps (YPCCC / YCOM)** — https://raw.githubusercontent.com/yaleschooloftheenvironment/Yale-Climate-Change-Opinion-Maps/main/YCOM5.0_2020_webdata_2020-08-19.csv — license: YPCCC custom (non-commercial academic); format: csv; cadence: annual
- **IDMC Global Internal Displacement Database (GIDD)** — https://data.humdata.org/dataset/gidd_conflict_disasters_context_sadd — license: CC BY; format: xlsx; cadence: annual
- **FAOSTAT Food and Agriculture Data** — https://www.fao.org/faostat/en/#data — license: CC BY 4.0; format: csv; cadence: annual

## Construction method
Country-level joining with country panel from Study 07

Pipeline: loaders `L130_load_nd_gain.py`, `L156_load_lancet_countdown.py`, `L157_load_idmc_displacement.py`, `L87_load_nd_gain.py`, `L89_load_ypccc_opinion.py`, `L91_load_faostat.py` fetch raw files to `data/raw/`; processors
`P109_process_lancet_countdown.py`, `P110_process_idmc_displacement.py`, `P87_process_nd_gain.py`, `P89_process_ypccc_opinion.py`, `P91_process_faostat.py` harmonize them to `data/processed/`; merge script(s) M16_merge_socio_panel.py
build the study panel `data/merged/STUDY_16_socio_panel.parquet`;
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
