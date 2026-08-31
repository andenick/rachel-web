# DPR — Paleoclimate Reconstructions Panel (STUDY_15_PALEOCLIMATE)

## What this covers
Proxy panel + reconstructions (ice cores, tree rings, sediments)

Published series (9): R077_paleo_ch4_ppb_law_dome, R078_paleo_co2_ppm_bereiter, R079_paleo_co2_ppm_epica, R080_paleo_co2_ppm_law_dome, R081_paleo_co2_ppm_vostok, R082_paleo_d18o_per_mil_lr04, R083_paleo_n2o_ppb_law_dome, R084_paleo_temp_anomaly_c_epica, R085_paleo_temp_anomaly_c_temp12k

## Source
- **EPICA Dome C 800kyr CO2 (Luthi et al. 2008)** — https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/epica_domec/edc-co2.txt — license: public domain (NCEI); format: txt; cadence: static
- **EPICA Dome C Deuterium / Temperature 800kyr (Jouzel et al. 2007)** — https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/epica_domec/edc3deuttemp2007-noaa.txt — license: public domain (NCEI); format: txt; cadence: static
- **LR04 Benthic d18O Stack (Lisiecki & Raymo 2005)** — https://www.ncei.noaa.gov/pub/data/paleo/contributions_by_author/lisiecki2005/lisiecki2005-d18o-stack-noaa.txt — license: public domain (NCEI); format: txt; cadence: static
- **Bereiter et al. 2015 Antarctic CO2 Composite (800 kyr)** — https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/antarctica2015co2composite-noaa.txt — license: public domain (NCEI); format: txt; cadence: static
- **Temperature-12k Holocene Database (Kaufman et al. 2020)** — https://www.ncei.noaa.gov/pub/data/paleo/reconstructions/climate12k/temperature/version1.0.0/Temperature12k_v1_0_0_stack.csv — license: CC BY; format: csv; cadence: static
- **Marcott et al. 2013 Holocene Global Temperature Reconstruction** — https://www.ncei.noaa.gov/pub/data/paleo/contributions_by_author/marcott2013/marcott2013.txt — license: public domain (NCEI); format: txt; cadence: static

## Construction method
NOAA WDS Paleo + PANGAEA + ITRDB + PAGES 2k; multi-proxy joining

Pipeline: loaders `L140_load_vostok_co2.py`, `L141_load_law_dome.py`, `L152_load_epica_co2.py`, `L154_load_lr04_benthic.py`, `L82_load_epica_temp.py`, `L84_load_bereiter_co2.py`, `L85_load_temp12k.py`, `L86_load_marcott_holocene.py` fetch raw files to `data/raw/`; processors
`P107_process_lr04_benthic.py`, `P81_process_epica_co2.py`, `P82_process_epica_temp.py`, `P84_process_bereiter_co2.py`, `P85_process_temp12k.py`, `P86_process_marcott_holocene.py` harmonize them to `data/processed/`; merge script(s) M15_merge_paleo_panel.py
build the study panel `data/merged/STUDY_15_paleo_panel.parquet`;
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
