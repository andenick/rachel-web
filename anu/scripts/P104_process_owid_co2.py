# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P104 — Process OWID CO2 dataset to tidy long format.

Input:  data/raw/owid_co2/owid_co2_data_<date>.csv (~14 MB)
Output: data/processed/owid_co2_panel.parquet

Schema: iso3, year, indicator, value, units, source_id, extracted_at, processed_at

Keeps key emissions/energy/capita indicators. Drops entity rows without iso_code
(those are regional aggregates like "World", "Asia", etc.) — they are kept
separately as iso3 "OWID_WRL" / "OWID_ASIA" etc.
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed

HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"

INDICATORS = {
    "co2":                          ("Mt_CO2",      "fossil CO2 emissions"),
    "co2_including_luc":            ("Mt_CO2",      "fossil + LULUCF CO2"),
    "co2_per_capita":               ("t_CO2_pc",    "per-capita fossil CO2"),
    "co2_including_luc_per_capita": ("t_CO2_pc",    "per-capita fossil + LULUCF"),
    "co2_per_gdp":                  ("kg_per_USD",  "CO2 per dollar of GDP"),
    "cumulative_co2":               ("Mt_CO2",      "cumulative fossil CO2 since 1750"),
    "cumulative_co2_including_luc": ("Mt_CO2",      "cumulative fossil + LULUCF since 1750"),
    "ghg":                          ("Mt_CO2e",     "total GHG in CO2-equivalent"),
    "methane":                      ("Mt_CO2e",     "CH4 in CO2e"),
    "nitrous_oxide":                ("Mt_CO2e",     "N2O in CO2e"),
    "coal_co2":                     ("Mt_CO2",      "coal CO2"),
    "oil_co2":                      ("Mt_CO2",      "oil CO2"),
    "gas_co2":                      ("Mt_CO2",      "gas CO2"),
    "cement_co2":                   ("Mt_CO2",      "cement CO2"),
    "land_use_change_co2":          ("Mt_CO2",      "LULUCF CO2 only"),
    "share_global_co2":             ("pct",         "share of annual global CO2"),
    "share_global_cumulative_co2":  ("pct",         "share of cumulative global CO2"),
    "primary_energy_consumption":   ("TWh",         "primary energy"),
    "energy_per_capita":            ("kWh_pc",      "energy per capita"),
    "population":                   ("persons",     "population"),
    "gdp":                          ("USD_2011",    "GDP (intl $2011 PPP)"),
}


def main() -> Path:
    raw = sorted((HERE / "data" / "raw" / "owid_co2").glob("owid_co2_data_*.csv"))
    if not raw:
        raise FileNotFoundError("no OWID raw file; run L60")
    in_path = raw[-1]
    print(f"[P104] reading {in_path.name}")

    df = pd.read_csv(in_path, low_memory=False)
    # OWID uses iso_code (may be empty for region aggregates); also has owid_xxx for region codes
    # Keep all rows but flag iso3 = iso_code; for aggregates iso_code is empty
    df["iso3"] = df["iso_code"].fillna("").str.strip()
    # For non-country rows, derive a synthetic iso3 from country name
    aggregates = df["iso3"] == ""
    df.loc[aggregates, "iso3"] = "OWID_" + df.loc[aggregates, "country"].str.upper().str.replace(" ", "_").str.replace(r"[^\w_]", "", regex=True)

    keep_cols = ["iso3", "country", "year"] + list(INDICATORS.keys())
    available = [c for c in keep_cols if c in df.columns]
    missing = [c for c in INDICATORS if c not in df.columns]
    if missing:
        print(f"[P104] WARNING: OWID columns not present: {missing}")
    sub = df[available].copy()

    long = sub.melt(id_vars=["iso3", "country", "year"],
                     var_name="indicator", value_name="value")
    long = long.dropna(subset=["value"])
    long["units"] = long["indicator"].map({k: v[0] for k, v in INDICATORS.items()})
    long["description"] = long["indicator"].map({k: v[1] for k, v in INDICATORS.items()})
    long["year"] = long["year"].astype(int)
    long = long.sort_values(["iso3", "indicator", "year"]).reset_index(drop=True)

    long = attach_provenance_columns(long, source_ids=["OWID_CO2"])

    PROC.mkdir(parents=True, exist_ok=True)
    out = PROC / "owid_co2_panel.parquet"
    long.to_parquet(out, index=False)

    n_countries = long["iso3"].nunique()
    n_indicators = long["indicator"].nunique()
    yr_min, yr_max = long["year"].min(), long["year"].max()
    print(f"[P104] wrote {out}  ({len(long):,} rows, {n_countries} iso3 entities, {n_indicators} indicators, {yr_min}-{yr_max})")

    # Headline checks
    co2_world_2024 = long[(long["iso3"] == "OWID_WORLD") & (long["indicator"] == "co2") & (long["year"] == 2024)]["value"]
    if not co2_world_2024.empty:
        print(f"[P104] WORLD CO2 2024: {co2_world_2024.iloc[0]:.1f} Mt CO2 ({co2_world_2024.iloc[0]/1000:.2f} Gt)")
    cum_us = long[(long["iso3"] == "USA") & (long["indicator"] == "cumulative_co2_including_luc")].sort_values("year")
    if not cum_us.empty:
        print(f"[P104] USA cumulative CO2+LUC ({cum_us['year'].iloc[-1]}): {cum_us['value'].iloc[-1]:.0f} Mt (~{cum_us['value'].iloc[-1]/1000:.0f} Gt)")

    stamp_processed("owid_co2_panel", ["OWID_CO2"], [in_path], out, len(long),
                     notes="Long-format country-year-indicator panel from OWID")
    return out


if __name__ == "__main__":
    main()
