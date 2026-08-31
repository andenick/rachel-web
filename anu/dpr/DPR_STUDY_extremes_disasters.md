# DPR — Extremes + Disasters Panel (STUDY_11_EXTREMES_DISASTERS)

## What this covers
Event-level disasters + extreme indices

Published series (4): R058_extremes_disaster_event, R059_extremes_fire_monthly, R060_extremes_flood_event, R061_extremes_tornado_event

## Source
- **DFO — Dartmouth Flood Observatory Global Flood Archive** — https://zenodo.org/records/19288171/files/Global_Flood_Records.csv — license: CC BY 4.0; format: csv; cadence: irregular
- **HadEX3 — Global Gridded Climate Extremes Indices** — https://www.metoffice.gov.uk/hadobs/hadex3/download.html — license: UK Open Government Licence v3; format: netcdf; cadence: static
- **GFED5 — Global Fire Emissions Database (summary tables)** — https://www.globalfiredata.org/tables/ — license: Freely available for research; cite Andela et al.; format: txt; cadence: monthly
- **NOAA SPC — Severe Storm Reports (Tornado, Hail, Wind)** — https://www.spc.noaa.gov/wcm/data/1950-2024_actual_tornadoes.csv — license: US Government Public Domain; format: csv; cadence: daily
- **NASA FIRMS — Global Active Fire Detections (MODIS + VIIRS)** — https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/VIIRS_NOAA21_NRT/world/10/2026-06-01 — license: public domain (NASA); format: csv; cadence: daily **auth: firms**

## Construction method
EM-DAT events; FIRMS active fires; HadEX3 climate extreme indices

Pipeline: loaders `L67_load_dfo_flood.py`, `L68_load_hadex3.py`, `L69_load_gfed.py`, `L70_load_spc_storms.py`, `L159_load_firms.py` fetch raw files to `data/raw/`; processors
`P67_process_dfo_flood.py`, `P68_process_hadex3.py`, `P69_process_gfed.py`, `P70_process_spc_storms.py`, `P159_process_firms.py` harmonize them to `data/processed/`; merge script(s) M11_merge_extremes_panel.py
build the study panel `data/merged/STUDY_11_extremes_panel.parquet`;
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
