# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""M07 — Merge country emissions into a unified country×year panel.

Strategy:
- OWID is the primary source for headline fossil CO2 + GHG totals (curated, has per_capita/per_gdp)
- PRIMAP HISTCR provides sectoral and gas-specific detail (kept separate; queried by A##)

This M07 builds the country×year AGGREGATE panel: per-country annual numbers
used by A_HRL01, A_LINK01, A_DEC01, A_INEQ01, A_CPC01.

Output: data/merged/STUDY_07_country_panel.parquet
Schema:
    iso3, country, year, population, gdp_intl_usd_2011,
    fossil_co2_mt, co2_incl_luc_mt, ghg_co2e_mt, ch4_co2e_mt, n2o_co2e_mt,
    coal_co2_mt, oil_co2_mt, gas_co2_mt, cement_co2_mt, luc_co2_mt,
    cumulative_fossil_co2_mt, cumulative_co2_incl_luc_mt,
    co2_per_capita_t, co2_per_gdp_kg_per_usd,
    share_global_co2_pct, share_global_cumulative_co2_pct,
    primary_energy_twh, energy_per_capita_kwh,
    source_id, extracted_at, processed_at
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed


HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_07_country_panel.parquet"

INDICATOR_MAP = {
    "co2": "fossil_co2_mt",
    "co2_including_luc": "co2_incl_luc_mt",
    "ghg": "ghg_co2e_mt",
    "methane": "ch4_co2e_mt",
    "nitrous_oxide": "n2o_co2e_mt",
    "coal_co2": "coal_co2_mt",
    "oil_co2": "oil_co2_mt",
    "gas_co2": "gas_co2_mt",
    "cement_co2": "cement_co2_mt",
    "land_use_change_co2": "luc_co2_mt",
    "cumulative_co2": "cumulative_fossil_co2_mt",
    "cumulative_co2_including_luc": "cumulative_co2_incl_luc_mt",
    "co2_per_capita": "co2_per_capita_t",
    "co2_per_gdp": "co2_per_gdp_kg_per_usd",
    "share_global_co2": "share_global_co2_pct",
    "share_global_cumulative_co2": "share_global_cumulative_co2_pct",
    "primary_energy_consumption": "primary_energy_twh",
    "energy_per_capita": "energy_per_capita_kwh",
    "population": "population",
    "gdp": "gdp_intl_usd_2011",
}


def main() -> Path:
    owid = pd.read_parquet(PROC / "owid_co2_panel.parquet")
    print(f"[M07] OWID input: {len(owid):,} rows")

    keep = owid[owid["indicator"].isin(INDICATOR_MAP)].copy()
    keep["col"] = keep["indicator"].map(INDICATOR_MAP)

    pivot = keep.pivot_table(index=["iso3", "country", "year"], columns="col", values="value", aggfunc="first").reset_index()
    pivot.columns.name = None

    pivot = pivot.sort_values(["iso3", "year"]).reset_index(drop=True)
    pivot = attach_provenance_columns(pivot, source_ids=["OWID_CO2"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pivot.to_parquet(OUT, index=False)
    print(f"[M07] wrote {OUT}  ({len(pivot):,} rows, {pivot['iso3'].nunique()} entities, {pivot['year'].min()}-{pivot['year'].max()})")

    # Headlines
    w = pivot[(pivot["iso3"] == "OWID_WORLD") & (pivot["year"] == 2024)]
    if not w.empty:
        r = w.iloc[0]
        if pd.notna(r.get("fossil_co2_mt")):
            print(f"[M07] WORLD 2024 fossil CO2: {r['fossil_co2_mt']/1000:.2f} Gt")
        if pd.notna(r.get("ghg_co2e_mt")):
            print(f"[M07] WORLD 2024 GHG (CO2e): {r['ghg_co2e_mt']/1000:.2f} Gt")
    usa = pivot[(pivot["iso3"] == "USA") & (pivot["year"] == 2024)]
    if not usa.empty:
        r = usa.iloc[0]
        print(f"[M07] USA 2024 fossil: {r.get('fossil_co2_mt', 'NA')} Mt; per capita: {r.get('co2_per_capita_t', 'NA')} t")

    stamp_processed("STUDY_07_country_panel", ["OWID_CO2"], [PROC / "owid_co2_panel.parquet"],
                     OUT, len(pivot),
                     notes="Country-year aggregate panel from OWID; PRIMAP sectoral detail kept separate at primap_hist_panel.parquet")
    return OUT


if __name__ == "__main__":
    main()
