# DPR — Air Quality Panel (STUDY_14_AIR_QUALITY)

## What this covers
Station + satellite AQ panel (PM, NO2, SO2, CO, O3)

Published series (1): R076_openaq_monitoring_coverage

## Source
- **EEA Air Quality e-Reporting** — https://www.eea.europa.eu/en/datahub/datahubitem-view/3b390c9c-f321-490a-b25a-ae93b2ed80c1 — license: EEA standard re-use policy (CC-BY compatible); format: csv; cadence: annual
- **OpenAQ v3 — Global Air Quality Monitoring Locations** — https://api.openaq.org/v3/locations?limit=1000&parameter_id=2 — license: CC BY 4.0; format: json; cadence: irregular **auth: openaq**

## Construction method
OpenAQ station data + TROPOMI satellite columns + GFED wildfire smoke

Pipeline: loaders `L92_load_eea_aq.py`, `L158_load_openaq.py` fetch raw files to `data/raw/`; processors
`P92_process_eea_aq.py`, `P158_process_openaq.py` harmonize them to `data/processed/`; merge script(s) M14_merge_aq_panel.py
build the study panel `data/merged/STUDY_14_aq_panel.parquet`;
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
