# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P105 — Process OWID Energy dataset to tidy long format.

Extracts key electricity-mix + carbon-intensity indicators per country×year.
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
    # Generation in TWh
    "electricity_generation":        ("TWh",    "total electricity generation"),
    "coal_electricity":              ("TWh",    "coal-fired electricity"),
    "gas_electricity":               ("TWh",    "gas-fired electricity"),
    "oil_electricity":               ("TWh",    "oil-fired electricity"),
    "nuclear_electricity":           ("TWh",    "nuclear electricity"),
    "hydro_electricity":             ("TWh",    "hydro electricity"),
    "wind_electricity":              ("TWh",    "wind electricity"),
    "solar_electricity":             ("TWh",    "solar electricity"),
    "biofuel_electricity":           ("TWh",    "biofuel electricity"),
    "other_renewable_electricity":   ("TWh",    "other renewable electricity"),
    "fossil_electricity":            ("TWh",    "total fossil electricity"),
    "renewables_electricity":        ("TWh",    "total renewables electricity"),
    "low_carbon_electricity":        ("TWh",    "low-carbon (renewables + nuclear)"),
    # Shares
    "fossil_share_elec":             ("pct",    "fossil share of electricity"),
    "renewables_share_elec":         ("pct",    "renewables share of electricity"),
    "low_carbon_share_elec":         ("pct",    "low-carbon share of electricity"),
    "wind_share_elec":               ("pct",    "wind share of electricity"),
    "solar_share_elec":              ("pct",    "solar share of electricity"),
    "nuclear_share_elec":            ("pct",    "nuclear share of electricity"),
    # Primary energy
    "primary_energy_consumption":    ("TWh",    "primary energy consumption"),
    "fossil_fuel_consumption":       ("TWh",    "primary fossil fuel consumption"),
    "renewables_consumption":        ("TWh",    "primary renewables consumption"),
    "low_carbon_consumption":        ("TWh",    "primary low-carbon consumption"),
    # Per capita
    "per_capita_electricity":        ("kWh/p",  "electricity per capita"),
    "energy_per_capita":             ("kWh/p",  "primary energy per capita"),
    # Carbon intensity
    "carbon_intensity_elec":         ("gCO2/kWh", "carbon intensity of electricity"),
    # Population for reference
    "population":                    ("persons", "population"),
    "gdp":                           ("USD_2011", "GDP"),
}


def main() -> Path:
    raw = sorted((HERE / "data" / "raw" / "owid_energy").glob("owid_energy_data_*.csv"))
    if not raw:
        raise FileNotFoundError("no OWID Energy raw")
    in_path = raw[-1]
    print(f"[P105] reading {in_path.name}")
    df = pd.read_csv(in_path, low_memory=False)
    df["iso3"] = df["iso_code"].fillna("").str.strip()
    agg = df["iso3"] == ""
    df.loc[agg, "iso3"] = "OWID_" + df.loc[agg, "country"].str.upper().str.replace(" ", "_").str.replace(r"[^\w_]", "", regex=True)

    keep_cols = ["iso3", "country", "year"] + [c for c in INDICATORS if c in df.columns]
    missing = [c for c in INDICATORS if c not in df.columns]
    if missing:
        print(f"[P105] WARNING: missing OWID Energy columns: {missing}")
    sub = df[keep_cols].copy()
    long = sub.melt(id_vars=["iso3", "country", "year"], var_name="indicator", value_name="value")
    long = long.dropna(subset=["value"])
    long["units"] = long["indicator"].map({k: v[0] for k, v in INDICATORS.items()})
    long["year"] = long["year"].astype(int)
    long = long.sort_values(["iso3", "indicator", "year"]).reset_index(drop=True)
    long = attach_provenance_columns(long, source_ids=["OWID_ENERGY"])

    PROC.mkdir(parents=True, exist_ok=True)
    out = PROC / "owid_energy_panel.parquet"
    long.to_parquet(out, index=False)
    print(f"[P105] wrote {out}  ({len(long):,} rows, {long['iso3'].nunique()} entities, {long['indicator'].nunique()} indicators, {long['year'].min()}-{long['year'].max()})")

    # Headline checks
    w = long[(long["iso3"] == "OWID_WORLD") & (long["year"] == long["year"].max())]
    for ind in ["renewables_share_elec", "low_carbon_share_elec", "fossil_share_elec", "carbon_intensity_elec"]:
        row = w[w["indicator"] == ind]
        if not row.empty:
            print(f"[P105] WORLD {long['year'].max()} {ind}: {row.iloc[0]['value']:.2f} {row.iloc[0]['units']}")

    stamp_processed("owid_energy_panel", ["OWID_ENERGY"], [in_path], out, len(long),
                     notes="Country-year-indicator panel from OWID Energy; includes Ember-derived electricity columns")
    return out


if __name__ == "__main__":
    main()
