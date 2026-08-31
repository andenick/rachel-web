# DPR — Country Emissions Panel (multi-inventory) (STUDY_07_COUNTRY_EMISSIONS)

## What this covers
Country x year x sector x gas panel with provenance flags showing which inventory dominates each cell

Published series (1): R052_country_emissions_energy

## Source
- **OWID CO2 + GHG emissions dataset** — https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv — license: CC BY; format: csv; cadence: annual
- **PRIMAP-hist national historical emissions v2.7** — https://zenodo.org/records/17090760/files/Guetschow_et_al_2025a-PRIMAP-hist_v2.7_final_22-Aug-2025.csv?download=1 — license: CC BY; format: csv; cadence: annual
- **WRI Climate Watch — Historical GHG (CAIT)** — https://www.climatewatchdata.org/api/v1/data/historical_emissions — license: CC BY; format: json; cadence: annual
- **EDGAR v8 GHG — JRC Global Emissions (country totals)** — https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/EDGAR/datasets/v80_GHG/ — license: CC BY 4.0 (EU). IEA-EDGAR CO2 component: CC BY-NC-ND 4.0; format: netcdf; cadence: annual
- **CEDS — Community Emissions Data System v2025-03-18** — https://zenodo.org/records/15059442/files/CEDS_emissions_by_sector_country_fuel_v2025_03_18.csv — license: Open source (PNNL/JGCRI). Free for research.; format: csv; cadence: annual
- **GCP — Global Carbon Budget 2024 Data Supplement** — https://zenodo.org/records/13968761/files/GCB2024v1.1.zip — license: CC BY 4.0; format: xlsx; cadence: annual
- **NOAA CarbonTracker CT2022 — CO2 Flux Inversions** — https://gml.noaa.gov/aftp/products/carbontracker/co2/CT2022/flux/global_total_monthly.txt — license: NOAA data policy: free and unrestricted; format: txt; cadence: monthly

## Construction method
ISO3 + EDGAR sector codes; 7-source reconciliation

Pipeline: loaders `L150_load_owid_co2.py`, `L61_load_primap_hist.py`, `L62_load_edgar_ghg.py`, `L63_load_ceds.py`, `L64_load_gcp_carbon_budget.py`, `L65_load_noaa_carbontracker.py` fetch raw files to `data/raw/`; processors
`P104_process_owid_co2.py`, `P61_process_primap_hist.py`, `P62_process_edgar_ghg.py`, `P63_process_ceds.py`, `P64_process_gcp_carbon_budget.py`, `P65_process_noaa_carbontracker.py` harmonize them to `data/processed/`; merge script(s) M07_merge_emissions_panel.py
build the study panel `data/merged/STUDY_07_emissions_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

### Browser-only downloads

Some sources in this study serve their files through JavaScript pages; the loaders fetch what HTTP allows and document the manual step:
- `L64_load_gcp_carbon_budget.py`: Global Carbon Budget download is browser-gated

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
