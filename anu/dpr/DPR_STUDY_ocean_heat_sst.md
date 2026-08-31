# DPR — Ocean Heat Content + SST Ensemble (STUDY_04_OCEAN_HEAT_SST)

## What this covers
Ocean energy budget series; SST 3-product ensemble

Published series (9): R021_ocean_co_vmr_500hpa_airs, R022_ocean_ohc_nh_noaa_ohc, R023_ocean_ohc_sh_noaa_ohc, R024_ocean_ohc_world_iap, R025_ocean_ohc_world_noaa_ohc, R026_ocean_sst_ersstv5, R027_ocean_sst_hadisst, R028_ocean_sst_soda, R029_ocean_surface_temp_glodap

## Source
- **NOAA Ocean Heat Content 0-2000m** — https://www.ncei.noaa.gov/data/oceans/woa/DATA_ANALYSIS/3M_HEAT_CONTENT/DATA/basin/3month/h22-w0-2000m.dat — license: public domain; format: txt; cadence: quarterly
- **HadISST — Met Office Hadley Centre Sea Ice and SST** — https://hadleyserver.metoffice.gov.uk/hadisst/data/HadISST_sst.nc.gz — license: Crown Copyright — free for non-commercial research; format: netcdf; cadence: monthly
- **NOAA Extended Reconstructed SST v5** — https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/netcdf/ersst.v5.202412.nc — license: public domain; format: netcdf; cadence: monthly
- **IAP Ocean Heat Content v4.2 (Institute of Atmospheric Physics)** — http://www.ocean.iap.ac.cn/ftp/cheng/IAPv4.2_Ocean_heat_content_0_6000m/2000_2009.zip — license: free for research — citation required; format: netcdf; cadence: monthly
- **RAPID-MOCHA AMOC Transport at 26.5 deg N** — https://rapid.ac.uk/data/data-download — license: free and open — citation required; format: csv; cadence: 12-hourly
- **GLODAPv2.2023 — Global Ocean Data Analysis Project** — https://www.ncei.noaa.gov/data/oceans/ncei/ocads/data/0283442/GLODAPv2.2023_Merged_Master_File.csv — license: free for research — citation required; format: csv; cadence: static
- **SODA 3.3.1 Ocean Reanalysis (UMD)** — https://coastwatch.pfeg.noaa.gov/erddap/griddap/erdSoda331oceanmday.csv?temp%5B(2015-01-01T00:00:00Z)%3A1%3A(2015-12-01T00:00:00Z)%5D%5B(5.03355)%3A1%3A(5.03355)%5D%5B(0.25)%3A1%3A(89.75)%5D%5B(0.25)%3A1%3A(359.75)%5D — license: free for research — citation required; format: csv; cadence: monthly
- **EN.4.2.2 Subsurface Ocean Temperature and Salinity** — https://hadleyserver.metoffice.gov.uk/en4/data/en4-2-1/EN.4.2.2.p.analysis.g10.202605.nc.gz — license: free for non-commercial research — citation required; format: netcdf; cadence: monthly
- **MARGO LGM Paleo SST Reconstruction** — https://www.ncei.noaa.gov/pub/data/paleo/paleocean/margo/ngs-2008-09-00905-table-s9.txt — license: PANGAEA CC BY; format: txt; cadence: static

## Construction method
Monthly OHC + monthly SST; cross-source spread

Pipeline: loaders `L30_load_noaa_ohc.py`, `L31_load_hadisst.py`, `L32_load_ersst_v5.py`, `L33_load_iap_ohc.py`, `L34_load_rapid_amoc.py`, `L35_load_glodap.py`, `L36_load_soda.py`, `L37_load_en4.py` fetch raw files to `data/raw/`; processors
`P30_process_noaa_ohc.py`, `P31_process_hadisst.py`, `P32_process_ersst_v5.py`, `P33_process_iap_ohc.py`, `P34_process_rapid_amoc.py`, `P35_process_glodap.py`, `P36_process_soda.py`, `P37_process_en4.py` harmonize them to `data/processed/`; merge script(s) M04_merge_ocean_panel.py
build the study panel `data/merged/STUDY_04_ocean_panel.parquet`;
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
