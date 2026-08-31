# DPR — Global Surface Temperature Harmonized Panel (STUDY_01_GLOBAL_TEMPERATURE)

## What this covers
Single defensible global surface temperature series with cross-product uncertainty envelope from 4 independent records

Published series (1): R001_global_temperature_ensemble

## Source
- **NASA GISTEMP v4 — Global Surface Temperature Anomaly** — https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv — license: public domain; format: csv; cadence: monthly
- **NOAA GlobalTemp v6 — Combined Land+Ocean** — https://www.ncei.noaa.gov/data/noaa-global-surface-temperature/v6/access/timeseries/aravg.mon.land_ocean.90S.90N.v6.0.0.202512.asc — license: public domain; format: txt; cadence: monthly
- **HadCRUT5 — Met Office Hadley + UEA CRU** — https://www.metoffice.gov.uk/hadobs/hadcrut5/data/HadCRUT.5.1.0.0/analysis/diagnostics/HadCRUT.5.1.0.0.analysis.summary_series.global.monthly.csv — license: Open Government Licence; format: csv; cadence: monthly
- **Berkeley Earth Global Temperature** — https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Global/Land_and_Ocean_complete.txt — license: CC BY; format: txt; cadence: monthly
- **UK Met Office HadUK-Grid v1.3.2.ceda** — https://data.ceda.ac.uk/badc/ukmo-hadobs/data/insitu/MOHC/HadOBS/HadUK-Grid/v1.3.2.ceda/60km/tas/mon/v20260512/ — license: Open Government Licence v3; format: netcdf; cadence: monthly

## Construction method
Re-baseline all 4 records to common 1991-2020 (also 1850-1900 for PI warming); ensemble min/median/max as uncertainty

Pipeline: loaders `L01_load_gistemp.py`, `L02_load_noaa_globaltemp.py`, `L03_load_hadcrut5.py`, `L04_load_berkeley_earth.py`, `L142_load_uah_tlt.py`, `L145_load_ncep_r1_air.py`, `L42_load_rss_tlt.py`, `L43_load_crutem5.py`, `L45_load_cowtan_way.py`, `L94_load_haduk_grid.py` fetch raw files to `data/raw/`; processors
`P01_process_gistemp.py`, `P02_process_noaa_globaltemp.py`, `P03_process_hadcrut5.py`, `P04_process_berkeley_earth.py`, `P42_process_rss_tlt.py`, `P43_process_crutem5.py`, `P45_process_cowtan_way.py`, `P94_process_haduk_grid.py`, `P96_process_uah_tlt.py`, `P99_process_ncep_r1_air.py` harmonize them to `data/processed/`; merge script(s) M01_merge_temp_panel.py
build the study panel `data/merged/STUDY_01_temp_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Known issues

- **R001 NCEP_R1 member defect (documented, not corrected).** The NCEP_R1 member of the temperature ensemble sits near **-257** on the degC_anomaly scale — an absolute-Kelvin-level offset, i.e. the NCEP/NCAR R1 air-temperature member was ingested without conversion to the panel's anomaly convention. It ships verbatim (no value is ever edited); exclude it from ensemble statistics and cross-member comparisons. The other eight members (GISTEMP, NOAA_GlobalTemp, HadCRUT5, Berkeley_Earth, UAH_TLT, RSS_TLT, CRUTEM5, Cowtan_Way) are on their source anomaly conventions (units_basis = source_convention).

## Two merge variants (both shipped)

- **`V01_validate_all.py` (merge_temp_panel) produces the DEPLOYED panel schema**: product-name columns (GISTEMP, ..., NCEP_R1) on native source baselines — this is what `tools/build_web_package.py` sliced into R001 (verified: rebuilt members match the deployed parquet exactly on overlap).
- **`M01_merge_temp_panel.py` is the earlier re-baselined variant**: it shifts every member to a common 1991-2020 baseline (plus an 1850-1900 pre-industrial ensemble column). Use it when you need cross-member comparability; use the V01 panel to reproduce the site's downloads verbatim.

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
