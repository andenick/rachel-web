# DPR — Cryosphere Integrated Panel (STUDY_05_CRYOSPHERE)

## What this covers
Sea ice + glaciers + ice sheets + permafrost + snow

Published series (11): R030_cryo_arctic_ice_volume_piomas, R031_cryo_greenland_basal_mb_promice, R032_cryo_greenland_discharge_promice, R033_cryo_greenland_mass_balance_promice, R034_cryo_greenland_smb_promice, R035_cryo_sea_ice_annual_max_sh_nsidc, R036_cryo_sea_ice_annual_min_sh_nsidc, R037_cryo_sea_ice_area_osi_saf, R038_cryo_sea_ice_extent_osi_saf, R039_cryo_sea_ice_extent_mean_sh_nsidc, R040_cryo_snow_fraction_modis_modis

## Source
- **NSIDC Sea Ice Index v4 — daily/monthly extent + area** — https://noaadata.apps.nsidc.org/NOAA/G02135/north/monthly/data/N_seaice_extent_monthly_v3.0.csv — license: public domain; format: csv; cadence: monthly
- **OSI SAF Sea Ice Concentration CDR (EUMETSAT OSI-450-a)** — https://thredds.met.no/thredds/catalog/osisaf/met.no/ice/conc/catalog.html — license: EUMETSAT open data (free, cite); format: netcdf; cadence: daily
- **WGMS Fluctuations of Glaciers (FoG) Database** — https://wgms.ch/downloads/DOI-WGMS-FoG-2026-02-10.zip — license: CC BY 4.0; format: csv; cadence: annual
- **IMBIE Ice Sheet Mass Balance Inter-comparison** — http://imbie.org/data-files/imbie_dataset-2018_07_23.xlsx — license: CC BY 4.0; format: xlsx; cadence: episodic
- **GTN-P Global Terrestrial Network for Permafrost** — https://data.gtn-p.org/api/data — license: CC BY 4.0; format: json; cadence: annual
- **PIOMAS Arctic Sea Ice Volume (APL-UW v2.1)** — https://psc.apl.uw.edu/wordpress/wp-content/uploads/schweiger/ice_volume/PIOMAS.vol.daily.1979.2026.Current.v2.1.dat.gz — license: Open (academic citation requested); format: txt; cadence: monthly
- **PROMICE Greenland Ice Sheet Mass Balance (GEUS)** — https://doi.org/10.22008/FK2/OHI23Z — license: CC0 (public domain); format: csv; cadence: near-real-time
- **Arctic ROOS (Regional Ocean Observing System)** — https://arctic.eurogoos.eu/ — license: EuroGOOS open data policy; format: json; cadence: varied

## Construction method
Monthly sea ice extent (NH+SH); annual glacier MB; annual ice sheet mass change

Pipeline: loaders `L143_load_wgms_glaciers.py`, `L144_load_imbie_ice_sheets.py`, `L146_load_piomas_ice_volume.py`, `L40_load_nsidc_seaice.py`, `L41_load_osi_saf_seaice.py`, `L44_load_gtnp_permafrost.py`, `L46_load_promice_greenland.py`, `L47_load_arctic_roos.py` fetch raw files to `data/raw/`; processors
`P100_process_piomas_ice_volume.py`, `P40_process_nsidc_seaice.py`, `P41_process_osi_saf_seaice.py`, `P44_process_gtnp_permafrost.py`, `P46_process_promice_greenland.py`, `P47_process_arctic_roos.py`, `P97_process_wgms_glaciers.py`, `P98_process_imbie_ice_sheets.py` harmonize them to `data/processed/`; merge script(s) M05_merge_cryo_panel.py
build the study panel `data/merged/STUDY_05_cryo_panel.parquet`;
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
