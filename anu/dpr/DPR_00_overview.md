# DPR — Overview: the Rachel climate replication package

Rachel aggregates public climate observations across 13 domains into 15 study
panels; the site publishes 90 series (74 chartable) as true row-partition
slices of those panels. This package reproduces the pipeline from public
sources only.

## Architecture

`L## loaders` (public HTTP downloads; 87 of 92 sources are key-free) →
`P## processors` (harmonize units/baselines/long format) → `M## merges` (one
parquet panel per study) → site builder (chop panels into per-series files).
`V## validators` check the outputs.

## Honesty notes

- **R001 NCEP_R1 member defect**: see `DPR_STUDY_temperature.md` — the member
  ships verbatim at ~-257 vs degC_anomaly (level/units defect), flagged in
  `series_registry.json` (`quality.status = known_issues`).
- **Water Cycle panel QA flag** (V10 2026-07-05: 1 FAIL, 33 WARN) is carried
  on every one of that panel's series.
- 5 sources need free credentials (Earthdata, Copernicus CDS, OpenAQ, FIRMS,
  IIASA guest login); 8 loader files document browser-only download steps.
  Nothing is fabricated when a download is unavailable: the loader records the
  gap and the panel proceeds without that member.
- `data/merged/` panel parquets are the pipeline's output; the site's
  `WEB_MANIFEST.json` records the build-time row counts this package's
  pipeline produced.

Generated 2026-08-26 from `project_registry.json`, `utils/sources.py`, and the
deployed web package manifest.
