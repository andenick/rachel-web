# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P63 -- Process CEDS global emissions inventory into tidy parquet.

Input:  data/raw/ceds/ceds_emissions_*.csv
Output: data/processed/ceds_emissions_panel.parquet

Schema:
    iso3, year, sector, fuel, gas, emissions_kt, units, source_id, extracted_at, processed_at

CEDS CSV has columns: country, iso, sector, fuel, units, emissions, and year columns.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "CEDS"
SERIES_ID = "ceds_emissions_panel"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ceds"
    # 2026-07-04: L63 now downloads ZIP; extracted CSVs may use original CEDS names
    candidates = sorted(raw_dir.glob("ceds_emissions_*.csv"))
    if not candidates:
        candidates = sorted(raw_dir.glob("CEDS_emissions_*.csv"))
    if not candidates:
        # Last resort: any CSV extracted from the aggregate ZIP
        candidates = sorted(raw_dir.glob("*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No CEDS raw file in {raw_dir}; run L63 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P63] reading {raw_path.name} ({raw_path.stat().st_size:,} bytes)")

    # CEDS CSV is wide: country, iso, sector, fuel, units, <year columns...>
    df = pd.read_csv(raw_path, low_memory=False)
    print(f"[P63] raw: {len(df)} rows, cols={list(df.columns)[:10]}...")

    # Find year columns
    year_cols = []
    for c in df.columns:
        try:
            v = int(c)
            if 1750 <= v <= 2030:
                year_cols.append(c)
        except (ValueError, TypeError):
            pass

    # Identity columns (non-year)
    id_cols = [c for c in df.columns if c not in year_cols]

    print(f"[P63] year columns: {len(year_cols)} (range: {year_cols[0]}-{year_cols[-1]})")
    print(f"[P63] id columns: {id_cols}")

    # Melt to long format
    long = df.melt(id_vars=id_cols, value_vars=year_cols,
                    var_name="year", value_name="emissions")
    long["year"] = pd.to_numeric(long["year"], errors="coerce")
    long["emissions"] = pd.to_numeric(long["emissions"], errors="coerce")
    long = long.dropna(subset=["year", "emissions"])

    # Normalize column names
    col_map = {}
    for c in long.columns:
        cl = c.lower()
        if "iso" in cl and "country" not in cl:
            col_map[c] = "iso3"
        elif "country" in cl:
            col_map[c] = "country"
        elif "sector" in cl:
            col_map[c] = "sector"
        elif "fuel" in cl:
            col_map[c] = "fuel"
        elif "gas" in cl or "emission" in cl or "species" in cl:
            col_map[c] = "gas"
        elif "unit" in cl:
            col_map[c] = "units"
    long = long.rename(columns=col_map)

    # Ensure required columns
    for col in ["iso3", "sector", "gas"]:
        if col not in long.columns:
            long[col] = "unknown"

    long["units"] = long.get("units", "kt")
    long = long.rename(columns={"emissions": "emissions_kt"})

    cols_out = ["iso3", "year", "sector", "gas", "emissions_kt", "units"]
    if "fuel" in long.columns:
        cols_out.insert(3, "fuel")
    if "country" in long.columns:
        cols_out.insert(1, "country")
    available = [c for c in cols_out if c in long.columns]

    long = long[available].copy()
    long["year"] = long["year"].astype(int)
    long = long.sort_values(["iso3", "gas", "year"]).reset_index(drop=True)

    n_countries = long["iso3"].nunique() if "iso3" in long.columns else "?"
    print(f"[P63] processed: {len(long):,} rows, {n_countries} countries, "
          f"{long['gas'].nunique()} gases, {long['year'].min()}-{long['year'].max()}")

    long = attach_provenance_columns(long, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    long.to_parquet(out_path, index=False)
    print(f"[P63] wrote {out_path}  ({len(long):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(long),
        notes="CEDS v2025-03-18 global emissions by country, sector, fuel, gas. "
              "Species: BC, CO, CO2, CH4, N2O, NH3, NMVOC, NOx, OC, SO2. "
              "1750-2023. Units: kt/year.",
    )
    return out_path


if __name__ == "__main__":
    main()