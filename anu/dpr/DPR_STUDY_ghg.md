# DPR — Atmospheric GHG Composite (STUDY_02_ATMOSPHERIC_GHG)

## What this covers
Multi-species multi-station GHG concentration record (CO2, CH4, N2O, halocarbons)

Published series (18): R002_ghg_co2, R003_ghg_ch4, R004_ghg_n2o, R005_ghg_co, R006_ghg_cfc11, R007_ghg_cfc12, R008_ghg_cfc113, R009_ghg_ccl4, R010_ghg_ch3ccl3, R011_ghg_hcfc22, R012_ghg_hcfc141b, R013_ghg_hcfc142b, R014_ghg_hfc32, R015_ghg_hfc125, R016_ghg_hfc134a, R017_ghg_hfc143a, R018_ghg_hfc152a, R019_ghg_sf6

## Source
- **NOAA Mauna Loa CO2** — https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv — license: public domain; format: csv; cadence: monthly
- **NOAA Global Mean CO2 (flask network)** — https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_gl.csv — license: public domain; format: csv; cadence: monthly
- **NOAA Global Mean CH4 (flask network)** — https://gml.noaa.gov/webdata/ccgg/trends/ch4/ch4_mm_gl.csv — license: public domain; format: csv; cadence: monthly
- **NOAA Global Mean N2O** — https://gml.noaa.gov/webdata/ccgg/trends/n2o/n2o_mm_gl.csv — license: public domain; format: csv; cadence: monthly
- **Scripps CO2 Program — Mauna Loa monthly** — https://keelinglabsites.ucsd.edu/websitedataco2/monthly_in_situ_co2_mlo.csv — license: academic; format: csv; cadence: monthly

## Construction method
Monthly means by species; multi-station composites; satellite vs in-situ cross-validation

Pipeline: loaders `L10_load_noaa_mlo_co2.py`, `L11_load_noaa_global_co2.py`, `L12_load_noaa_global_ch4.py`, `L13_load_noaa_global_n2o.py`, `L14_load_scripps_co2.py`, `L51_load_agage.py` fetch raw files to `data/raw/`; processors
`P10_process_noaa_mlo_co2.py`, `P11_process_noaa_global_co2.py`, `P12_process_noaa_global_ch4.py`, `P13_process_noaa_global_n2o.py`, `P51_process_agage.py` harmonize them to `data/processed/`; merge script(s) M02_merge_ghg_panel.py
build the study panel `data/merged/STUDY_02_ghg_panel.parquet`;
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
