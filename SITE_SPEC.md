# SITE_SPEC — Rachel (climate.heterodata.org)

**Version:** v1.0 — 2026-08-24 — Part of Anu Framework v12.2 / the site estate
**Project of record**: the Rachel climate data aggregator (AnuData v3.0)
**Status**: spec-first, pre-build (SITE_BUILD_ORCHESTRATION: "no spec, no build")
**Accent**: `#0c4a6e` (deep-ocean blue; verified unused across the 16 ecosystem entries)

## Mission
Rachel measures the physical climate system and humanity's emissions response in one place —
global temperature, greenhouse gases, oceans, ice, water, extremes, and the policy ledger — from
named public statistical sources. It serves readers who want the observational record assembled,
harmonized, and downloadable rather than scattered across dozens of agency portals.

## Audience
Students, journalists, and researchers who need a defensible, source-named climate dataset with
transparent construction — not a modeling or advocacy product.

## North-star artifact
`/explore` with the **temperature + CO₂ anomaly explorer**: monthly global surface temperature
(1850–2026) charted against atmospheric CO₂ (1958–2026), the site's two flagship panels, with the
measured CO₂→temperature Granger association (p ≈ 1.4e-30, Rachel analysis A01) cited as the hook.

## In scope
The 15 merged study panels (this is the complete allowlist — counts are the 2026-08-24 parquet
re-measurement):

- Global Surface Temperature panel — 2,117 rows (GISTEMP, Berkeley Earth, HadCRUT, ERA5, JRA-55)
- Atmospheric GHG Composite — 139,005 rows (NOAA GML Mauna Loa, Scripps, NOAA GGGR)
- Sea Level Composite — 1,736 rows (NOAA star stations, CSIRO*, satellite altimetry)
- Ocean Heat + SST Ensemble — 2,113 rows (IAP, NOAA, HadISST, ERSST)
- Cryosphere Integrated Panel — 2,623 rows (NSIDC, IMBIE, PIOMAS, PROMICE, WGMS)
- Water Cycle Panel — 37,642 rows (GPCC, GLEAM, CHIRPS, SPEI, US Drought Monitor) — **carries QA flag**
- Country Emissions Panel — 48,978 rows (EDGAR, PRIMAP-hist, CEDS, Global Carbon Project)
- Energy Transitions Panel — 21,415 rows (Ember, EI Statistical Review)
- Tropical Cyclones Panel — 16,416 rows (HURDAT2, IBTrACS)
- Extremes + Disasters Panel — 94,348 rows (HadEX3, EM-DAT, SPC, IDMC)
- Climate Projections Panel — 371 rows (CMIP6/SSP scenario sample)
- Climate Policy + Pledges Panel — 109,568 rows (NDC Registry, Climate Action Tracker, Net Zero Tracker, ICAP)
- Air Quality Panel — 139 rows (OpenAQ, EEA)
- Paleoclimate Reconstructions Panel — 16,403 rows (proxy archives incl. Temp12k*)
- Socio-Climate Vulnerability Panel — 21,442 rows (ND-GAIN, World Bank CCKP)

Total across the 15 panels: **514,316 rows** (re-measured 2026-08-24; see the manifest drift note
for why other surfaces say 514,270 / 516,459 / "600K+").

## Out of scope
- The three PENDING studies: ozone (STUDY_03), aerosols (STUDY_04), facility-level emissions
  (STUDY_08) — not merged; not on the site.
- Forecasts, our own projections, climate modeling, and policy advocacy. The Projections panel
  presents published SSP scenario data only.
- Server-side data refresh: the site serves a static publish package (myrdal pattern); refresh
  happens in the Rachel pipeline, not in the container.
- Citation of any of the 13 permanently-unavailable loader sources (AR6, Temp12k bulk, CSIRO FTP,
  HadUK, RAPID …) as live coverage; where a panel includes a stub from a dead source it is named
  as such in PROVENANCE.csv.
- Nuclear/energy modeling beyond the Energy Transitions panel's published series.

## Data sources + KB pointers
All panels are built by `the Anu build tree` (96 registered sources;
`project_registry.json` v2.0.0 is the registry of record; per-study DPR-ish detail in the same
tree). Named original authorities per flagship panel:

- Temperature — NASA GISS (GISTEMP v4); Berkeley Earth; Met Office (HadCRUT5); ECMWF (ERA5)
- CO₂/GHG — NOAA Global Monitoring Laboratory (Mauna Loa); Scripps Institution of Oceanography
- Sea level — NOAA (tide gauges); NASA/CNES satellite altimetry products
- Country emissions — EDGAR (EC-JRC); PRIMAP-hist (Climate Analytics); Global Carbon Project
- Policy — UNFCCC NDC Registry; Climate Action Tracker; Energy & Climate Intelligence Unit

KB pointers: Rachel's Knowledge_Base material lives as API-documentation snapshots and reference
docs under the project inputs tree (this project is data-aggregation-first; no book-chapter KB
extraction backs the panels — provenance is per-source in the pipeline).

## Page inventory
| Route | Purpose | In-scope item it serves | Data-backed? |
|-------|---------|-------------------------|--------------|
| `/` | Landing + panel directory | all 15 | yes (counts) |
| `/explore` | Series explorer incl. north-star temp+CO₂ explorer | temperature, GHG, + all chartable | yes |
| `/study/<panel>` × 15 | One study page per merged panel | each In-scope bullet | yes |
| `/data` | Downloads: per-series CSV/parquet/XLSX + bundles | all 15 | yes |
| `/code` | Code bundle, build scripts (MIT) | all | yes |
| `/methodology` | Pipeline description, drift note, QA flags | all | yes |
| `/about` | What Rachel is; the trio cross-links (population, agriculture) | mission | no |
| `/healthz` | Count-bearing health (503 on missing package) | ops | yes |
| `/llms.txt` | Machine-readable site index | all | yes |
| `/__track` | Telemetry beacon | ops | no |

## Disclaimer block
The data on this site is reconstructed for research transparency and education. It may lag
official revisions or contain reconstruction error, and it is not a substitute for the original
source. For authoritative figures, defer to the named original source for each dataset.

Per-site original-source registry (defer-to list): **NASA GISS, NOAA (GML / NCEI / star),
Berkeley Earth, Met Office Hadley Centre, ECMWF, EC-JRC EDGAR, PRIMAP-hist, Global Carbon
Project, Scripps, NSIDC, UNFCCC NDC Registry, Climate Action Tracker** — the full per-panel
authorities live in the package PROVENANCE.csv, which the data dictionary names page-by-page.

## Acceptance checklist
- [ ] Every page traces to an In-scope item; no page serves an Out-of-scope item.
- [ ] Every data-backed page consumes the web publish package (`Rachel_Web_v1.0.0`) — no raw
      AnuData trees are served.
- [ ] Every study page meets STUDY_PAGE_STANDARD.md, carries the canonical disclaimer naming that
      panel's original sources, and displays units verbatim.
- [ ] The Water Cycle panel page displays its QA flag (V10 2026-07-05: 1 FAIL, 33 WARN) wherever
      its series appear.
- [ ] `/healthz` returns count-bearing JSON string-equal to WEB_MANIFEST counts and 503s on a
      missing data mount; verification anywhere uses counts, never bare HTTP 200.
- [ ] Site footer carries the canonical disclaimer (kit); no browser-permission requests;
      `Permissions-Policy` deny header shipped.
- [ ] No workspace paths or Arcanum-internal references appear anywhere in served content
      (P10/P11).
- [ ] D1–D13 build gate PASS with 0 FAIL before deploy (D13 via check_cdf.py).
