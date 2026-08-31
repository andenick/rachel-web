# DPR — Water Cycle Panel (STUDY_06_WATER_CYCLE)

## What this covers
Precipitation + ET + TWS + snow + drought indices

Published series (11): R041_water_drought_spei12, R042_water_precipitation, R043_water_river_discharge_station, R044_water_snow_area, R045_water_soil_moisture, R046_water_us_drought_d0, R047_water_us_drought_d1, R048_water_us_drought_d2, R049_water_us_drought_d3, R050_water_us_drought_d4, R051_water_us_drought_none

## Source
- **GPCC Full Data Monthly v2022 (DWD) — Gauge-Based Gridded Precipitation** — https://opendata.dwd.de/climate_environment/GPCC/full_data_monthly_v2022/25/ — license: free (WMO data policy, citation required); format: netcdf; cadence: monthly
- **CRU TS v4.09 — Monthly Land Climatology (Precipitation)** — https://crudata.uea.ac.uk/cru/data/hrg/cru_ts_4.09/cruts.2503051245.v4.09/pre/cru_ts4.09.1901.2024.pre.dat.nc.gz — license: free (acknowledgement/citation required); format: netcdf; cadence: monthly
- **CHIRPS v3.0 — Satellite-Gauge Merged Precipitation (Monthly)** — https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/netcdf/chirps-v3.0.monthly.nc — license: CC-BY 4.0 / public domain; format: netcdf; cadence: monthly
- **GPCP v2.3 Monthly Precipitation (NOAA PSL)** — https://downloads.psl.noaa.gov/Datasets/gpcp/precip.mon.mean.nc — license: free (NOAA PSL — acknowledgement requested); format: netcdf; cadence: monthly
- **Rutgers NH Snow Cover Extent (Weekly, CDR v01r01)** — https://climate.rutgers.edu/snowcover/files/wkcov.nhland.txt — license: free (NOAA NCEI CDR — citation required); format: txt; cadence: weekly
- **SPEIbase v2.9 — Global Standardized Precip-Evapotranspiration Index** — https://digital.csic.es/handle/10261/332007 — license: CC-BY 4.0; format: netcdf; cadence: monthly
- **US Drought Monitor — Weekly National Statistics** — https://usdmdataservices.unl.edu/api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi=us&startdate=1/1/2000&enddate=1/1/2030&statisticsType=1 — license: Public domain (NDMC/USDA/NOAA); format: csv; cadence: weekly
- **GLEAM v4 — Global Land Evaporation (Zenodo mirror)** — https://zenodo.org/records/14724263 — license: CC BY (free, citation required); format: netcdf; cadence: daily
- **ESA CCI Soil Moisture v09.2 — COMBINED Product (CEDA)** — https://dap.ceda.ac.uk/neodc/esacci/soil_moisture/data/daily_files/COMBINED/v09.2/ — license: free (ESA data policy — acknowledgement required); format: netcdf; cadence: daily
- **PERSIANN-CDR — Neural-Network Satellite Precipitation (NOAA CDR)** — https://www.ncei.noaa.gov/data/precipitation-persiann/access/ — license: free (NOAA CDR — citation required); format: netcdf; cadence: monthly
- **ERA5-Land Monthly Means — Precipitation + Soil + Snow (Copernicus CDS)** — https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-monthly-means — license: Copernicus License (free with attribution); format: netcdf; cadence: monthly **auth: cdsapi**

## Construction method
5-product precip ensemble (GPCC + CRU + CHIRPS + GPCP + PERSIANN); GLEAM ET; ERA5-Land; SPEI drought index; US Drought Monitor; Rutgers snow cover; ESA CCI soil moisture

Pipeline: loaders `L147_load_cru_ts.py`, `L149_load_gpcp.py`, `L50_load_gpcc.py`, `L52_load_chirps.py`, `L54_load_rutgers_snow.py`, `L55_load_spei.py`, `L56_load_us_drought.py`, `L57_load_gleam.py`, `L58_load_esa_cci_sm.py`, `L59_load_persiann.py`, `L60_load_era5_land.py` fetch raw files to `data/raw/`; processors
`P101_process_cru_ts.py`, `P103_process_gpcp.py`, `P50_process_gpcc.py`, `P52_process_chirps.py`, `P54_process_rutgers_snow.py`, `P55_process_spei.py`, `P56_process_us_drought.py`, `P57_process_gleam.py`, `P58_process_esa_cci_sm.py`, `P59_process_persiann.py`, `P60_process_era5_land.py` harmonize them to `data/processed/`; merge script(s) M06_merge_water_panel.py
build the study panel `data/merged/STUDY_06_water_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Known issues

- Panel QA flag from the internal build: **V10 2026-07-05: 1 FAIL, 33 WARN (Water Cycle panel)**

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
