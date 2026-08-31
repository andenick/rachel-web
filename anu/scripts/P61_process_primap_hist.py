# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P61 — Process PRIMAP-hist v2.7 wide CSV -> long format country-year-gas-sector panel.

Input:  data/raw/primap_hist/PRIMAP-hist_v2_6_*.csv (~75 MB despite filename, actually v2.7)
Output: data/processed/primap_hist_panel.parquet

PRIMAP source CSV columns: source, scenario (PRIMAP-hist), provenance, area (ISO3),
entity (gas: CO2, CH4, N2O, FGASES, KYOTOGHG_AR4GWP100 etc.), unit, category
(IPCC2006_PRIMAP code: 1, 1.A, 1.B, 2, M.AG, M.LULUCF, 4, 0 etc.), then year columns
1750-2024.

We melt to long: (iso3, year, gas, category, value_gg, scenario, provenance).
Values are in Gg of gas (or Gg CO2e for KYOTOGHG_AR4GWP100).
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed

HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"


def main() -> Path:
    raw = sorted((HERE / "data" / "raw" / "primap_hist").glob("PRIMAP-hist_*.csv"))
    if not raw:
        raise FileNotFoundError("no PRIMAP raw file; run L61")
    in_path = raw[-1]
    print(f"[P61] reading {in_path.name}")

    df = pd.read_csv(in_path, low_memory=False)
    print(f"[P61] raw shape: {df.shape}; columns sample: {df.columns[:10].tolist()}")

    # Identify year columns (numeric strings starting from 1750)
    year_cols = [c for c in df.columns if c.strip().isdigit() and 1700 <= int(c) <= 2030]
    id_cols = [c for c in df.columns if c not in year_cols]
    print(f"[P61] id cols: {id_cols}; n year cols: {len(year_cols)}")

    # Rename for consistency
    rename = {
        "scenario (PRIMAP-hist)": "scenario",
        "area (ISO3)": "iso3",
        "entity": "gas",
        "category (IPCC2006_PRIMAP)": "category",
    }
    df = df.rename(columns=rename)

    # Melt to long
    long = df.melt(id_vars=["source", "scenario", "provenance", "iso3", "gas", "unit", "category"],
                    value_vars=year_cols, var_name="year", value_name="value_gg")
    long["year"] = long["year"].astype(int)
    long = long.dropna(subset=["value_gg"])
    long = long.sort_values(["iso3", "gas", "category", "year"]).reset_index(drop=True)

    print(f"[P61] long shape: {long.shape}")

    # Free the wide df
    del df

    long = attach_provenance_columns(long, source_ids=["PRIMAP_HIST"])

    PROC.mkdir(parents=True, exist_ok=True)
    out = PROC / "primap_hist_panel.parquet"
    long.to_parquet(out, index=False)

    n_countries = long["iso3"].nunique()
    n_gases = long["gas"].nunique()
    n_categories = long["category"].nunique()
    yr_min, yr_max = long["year"].min(), long["year"].max()
    print(f"[P61] wrote {out}  ({len(long):,} rows, {n_countries} iso3, {n_gases} gases, {n_categories} categories, {yr_min}-{yr_max})")

    # Headline: world CO2 from PRIMAP (entity=CO2, category=0=Total, scenario=HISTCR=country-reported)
    world = long[(long["iso3"] == "EARTH") & (long["gas"] == "CO2") &
                  (long["category"] == "0") & (long["scenario"] == "HISTCR")]
    if world.empty:
        # Try without scenario filter
        world = long[(long["iso3"] == "EARTH") & (long["gas"] == "CO2") & (long["category"] == "0")]
    if not world.empty:
        latest = world.sort_values("year").tail(3)
        for _, r in latest.iterrows():
            print(f"[P61] EARTH CO2 cat=0 {int(r['year'])}: {r['value_gg']:.1f} Gg ({r['value_gg']/1e6:.2f} Gt; scenario={r['scenario']})")
    # USA CO2
    usa = long[(long["iso3"] == "USA") & (long["gas"] == "CO2") & (long["category"] == "0") & (long["scenario"] == "HISTCR")]
    if not usa.empty:
        latest = usa.sort_values("year").tail(1).iloc[0]
        print(f"[P61] USA CO2 cat=0 HISTCR {int(latest['year'])}: {latest['value_gg']:.1f} Gg ({latest['value_gg']/1e6:.2f} Gt)")

    stamp_processed("primap_hist_panel", ["PRIMAP_HIST"], [in_path], out, len(long),
                     notes="Long-format PRIMAP-hist v2.7 country-year-gas-category panel; values in Gg of gas or Gg CO2e for KYOTOGHG")
    return out


if __name__ == "__main__":
    main()
