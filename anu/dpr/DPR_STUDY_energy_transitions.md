# DPR — Energy Transitions Panel (STUDY_09_ENERGY_TRANSITIONS)

## What this covers
Country x year x technology panel + carbon intensity of electricity

Published series (1): R053_electricity_generation_energy_mix

## Source
- **OWID Energy dataset (integrated)** — https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv — license: CC BY; format: csv; cadence: annual
- **Ember Electricity Yearly Data** — https://files.ember-energy.org/public-downloads/yearly_full_release_long_format.csv — license: CC BY; format: csv; cadence: annual
- **Energy Institute Statistical Review of World Energy** — https://www.energyinst.org/statistical-review/resources-and-data-downloads — license: free for research with attribution; format: xlsx; cadence: annual

## Construction method
Multi-source country-electricity-mix harmonization

Pipeline: loaders `L151_load_owid_energy.py`, `L81_load_ember.py`, `L88_load_ei_stats_review.py` fetch raw files to `data/raw/`; processors
`P105_process_owid_energy.py`, `P88_process_ei_stats_review.py` harmonize them to `data/processed/`; merge script(s) M09_merge_energy_panel.py
build the study panel `data/merged/STUDY_09_energy_panel.parquet`;
the site's `tools/build_web_package.py` slices the panel into the published
per-series CSV/parquet/XLSX files.

### Browser-only downloads

Some sources in this study serve their files through JavaScript pages; the loaders fetch what HTTP allows and document the manual step:
- `L88_load_ei_stats_review.py`: EI Statistical Review download is browser-gated

## Transformations applied
Per the processors above (re-baselining, unit normalization, long-format
reshaping, ensemble statistics). No value is synthesized; missing stays missing.

## Validation
- Panel validators in `scripts/V0*.py` and the web package's build-time asserts
  (row-partition, units, two-way file coverage) — see WEB_MANIFEST.json
  `validators`.
- Coverage/row counts recorded per series in `series_registry.json`.
