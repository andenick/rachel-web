# DPR — Climate Policy + Pledges Panel (STUDY_13_POLICY_PLEDGES)

## What this covers
Country policy panel: NDCs, net-zero pledges, carbon prices, ETSs, climate finance, subsidies

Published series (6): R070_policy_cat_tracker, R071_policy_icap_ets, R072_policy_imf_subsidies, R073_policy_ndc_registry, R074_policy_net_zero_tracker, R075_policy_sabin_litigation

## Source
- **World Bank Carbon Pricing Dashboard** — https://datahub.io/climate-and-environment/carbon-pricing/_r/-/data/carbon-pricing-initiatives.csv — license: CC BY; format: csv; cadence: annual
- **UNFCCC NDC Registry (openclimatedata mirror)** — https://raw.githubusercontent.com/openclimatedata/ndcs/main/data/ndcs.csv — license: UNFCCC data policy: free for research; format: csv; cadence: ongoing
- **Climate Action Tracker (CAT) — portal-only** — https://climateactiontracker.org/ — license: CC BY; format: csv; cadence: continuous
- **Net Zero Tracker — Net Zero Stocktake** — https://zenodo.org/records/17143240 — license: CC BY 4.0; format: csv; cadence: annual
- **ICAP Emissions Trading Scheme (ETS) Map** — https://icapcarbonaction.com/en/ets — license: free for research, attribution required; format: csv; cadence: annual
- **IMF Fossil Fuel Subsidies Database** — https://www.imf.org/-/media/Files/Topics/energy-subsidies/imffossilfuelsubsidiesdata.xlsb — license: IMF data policy: free for research; format: xlsb; cadence: biennial
- **Sabin Center Climate Litigation Database** — https://www.climatecasechart.com/ — license: free for non-commercial use with attribution; format: csv; cadence: continuous

## Construction method
Multi-source country-level joining; multiple time series per country

Pipeline: loaders `L122_load_net_zero_tracker.py`, `L123_load_wb_carbon_pricing.py`, `L75_load_ndc_registry.py`, `L76_load_net_zero_tracker.py`, `L77_load_icap_ets.py`, `L78_load_imf_subsidies.py`, `L79_load_sabin_litigation.py`, `L80_load_cat_tracker.py` fetch raw files to `data/raw/`; processors
`P75_process_ndc_registry.py`, `P76_process_net_zero_tracker.py`, `P77_process_icap_ets.py`, `P78_process_imf_subsidies.py`, `P79_process_sabin_litigation.py`, `P80_process_cat_tracker.py` harmonize them to `data/processed/`; merge script(s) M13_merge_policy_panel.py
build the study panel `data/merged/STUDY_13_policy_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

### Browser-only downloads

Some sources in this study serve their files through JavaScript pages; the loaders fetch what HTTP allows and document the manual step:
- `L77_load_icap_ets.py`: ICAP ETS CSV download requires a browser (Drupal JS)
- `L78_load_imf_subsidies.py`: IMF subsidies dataset download is browser-gated
- `L79_load_sabin_litigation.py`: Sabin Center litigation export is browser-gated
- `L122_load_net_zero_tracker.py`: Net Zero Tracker bulk file is browser-gated

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
