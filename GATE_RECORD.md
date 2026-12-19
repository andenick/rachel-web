# Rachel — D1–D13 Pre-Deploy Gate Record

**Gated**: 2026-08-24 (item RS4, TRIO_SITES plan) · **Mode**: local tree render + live boot
**Verdict**: **PASS — 13/13 dimensions, 0 FAIL** (D7 conditional, see below; D13 7/7 checks)

| Dim | Verdict | Evidence (method: what was opened, by what check) |
|---|---|---|
| **D1 Data authenticity** HARD | **PASS** | Spot-check 5 series vs source panels: R001 wide-copy — chopped column set identical to `STUDY_01_temp_panel.parquet` (10 product columns); R002 `concentration_deseasonalized` max 429.1 present in `STUDY_02_ghg_panel.parquet`; R077 CH₄ max 1710 present in `STUDY_15_paleo_panel.parquet`; R041/R070 row-exact vs manifest (2,117/4795/1,453/40/2,004 all == `rows_data`). Package-level: builder asserted cell-identity at build; orchestrator independently re-measured 90 parquets = 514,316 rows = manifest = per-series sum. Water Cycle series carry `qa_flag` in manifest and on-page. No synthetic values (all rows trace to merged parquets; blocked_panels = []). Method: pandas reads of chopped CSV vs the source merged parquets. |
| D2 Completeness | PASS | 21 routes rendered 200 via `tools/render_static.py` (TestClient walk incl. 15 study pages + unknown-panel 404s tested); 95 pytest green. |
| D3 Offline | PASS | Only external `href`s in templates are ecosystem anchors (foodberg.org, nickanderson.us — switcher/footer by design); all JS/CSS vendored under `static/_shared/`. |
| D4 Identity | PASS | Kit header/footer partials (`templates/_shared/header.html`, `action-footer.html`) with Arcanum Research mark; consistent nav vocabulary from scaffold. |
| D5 UX | PASS | Landing states what+why + entry cards; default chart on load via `/explore` north-star (temp+CO₂) featured; empty/error states tested (503 degraded, 404 study). |
| D6 Ops | PASS | `/healthz` count-bearing (exact body verified on live boot: `ok package=mounted series=90 csv=90 parquet=90 xlsx=90 chartable=74`), 503 degraded on missing mount; telemetry `rachel`/`rachel-synthetic` split; no host ports; `restart: unless-stopped` (compose:42). |
| D7 Docs | **PASS (conditional)** | SITE_SPEC.md committed in tree; README present. `domains_registry.json` entry + `site_docs/rachel.md` land at TRIO1/TRIO2 when the route goes live (registry is tunnel-generated; site is deliberately unrouted pre-G-CF). Conditional closes at TRIO2. |
| D8 Depth parity | PASS | Blueprint skeleton complete: Explore/Data/Code/Methodology/About + 15 study pages; functional to the data ceiling (non-chartable series render tables, not broken charts — 74/90 chartable, 16 honest non-chartables). |
| **D9 Branding + dual-anchor** HARD | PASS | Single accent `#0c4a6e` (grep: no scaffold `#1d4ed8` remnants); ASK tokens/chrome from kit; ecosystem switcher serves vendored `ecosystem.json` (rachel entry present); footer dual anchors via kit partial. Hub↔site reciprocity completes at TRIO1 (canonical ecosystem + hub rebuild) — vendored entry already carries canonical URL `climate.heterodata.org`. |
| D10 Theme | PASS | `theme.css` uses `--ark-*` tokens; kit light/dark toggle in chrome; accent flows via `--ark-accent`. |
| D11 Charts | PASS | Server-side Plotly via kit template; transparent bg, accent colorway (inherited from kit `ark-plotly` mechanism). |
| D12 Rendering | PASS | No literal markdown in any of 21 rendered pages (grep `\*\*…\*\*` / `^## ` = 0); telemetry beacon `/__track` present. |
| **D13 CDF** HARD | **PASS 7/7** | `check_cdf.py --mode tree` over `tools/render_static.py` output (`_render_d13/`): a triad PASS, b offset 0.166≤0.40, c 21/21 action-footer, d llms.txt present, e bundle label == BUNDLE_MANIFEST TOTAL (75,420,588 B), f no JSON offerings, g advisory INFO only. |

**Post-gate fixes applied during RS4** (tree changes after RS3, all re-verified): ported
`tools/render_static.py` from the scaffold site (renders TestClient pages + llms.txt + BUNDLE_MANIFEST for
tree-mode D13); package text-artifact path scrub + zip/manifest/checksum reconciliation
(documented under MS3 state row; applied to both packages).

**Carry-forward notes**: (1) R001 `NCEP_R1` member ≈ −257…−261 vs declared `degC_anomaly` —
served unchanged, excluded from the north-star frame **by measurement** with on-page warning;
upstream Rachel-pipeline data-quality ticket. (2) D7 conditional closes at TRIO2; D9 reciprocity
+ D13 urls-mode re-run happen at TRIO1 post-route.
