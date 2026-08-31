# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P69 -- Process GFED5 global fire emissions summary tables into tidy parquet.

Input:  data/raw/gfed/ (CSV files from L69)
Output: data/processed/gfed5_monthly.parquet

Schema:
    date, year, month, region, variable, value, units,
    source_id, extracted_at, processed_at

GFED5 summary tables contain global and regional monthly totals for
burned area, carbon emissions, and species emissions (CO2, CO, CH4, etc.).
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "GFED"
SERIES_ID = "gfed5_monthly"


def _find_raw_dir() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gfed"
    if not raw_dir.exists():
        raise FileNotFoundError(f"No GFED raw data at {raw_dir}; run L69 first.")
    return raw_dir


def _parse_gfed_csv(path: Path, label: str) -> pd.DataFrame:
    """Parse a GFED5 summary CSV into a long dataframe."""
    print(f"[P69] reading {path.name} ({path.stat().st_size:,} bytes)")

    # GFED5 CSVs: typically Year, Month, Region, <value columns...>
    df = pd.read_csv(path, low_memory=False)
    df.columns = [c.strip() for c in df.columns]

    # Identify date and region columns
    month_cols = []
    if "Month" in df.columns and "Year" in df.columns:
        df["date"] = pd.to_datetime(
            df["Year"].astype(str) + "-" + df["Month"].astype(str).str.zfill(2) + "-01",
            utc=True,
        )
        df["year"] = pd.to_numeric(df["Year"], errors="coerce")
        df["month"] = pd.to_numeric(df["Month"], errors="coerce")
        month_cols = ["date", "year", "month"]
    elif "year" in [c.lower() for c in df.columns]:
        month_cols = ["year"]

    region_col = next((c for c in df.columns if c.lower() in ("region", "area", "basin")), None)
    id_cols = month_cols + ([region_col] if region_col else [])

    # Value columns (everything else)
    value_cols = [c for c in df.columns if c not in id_cols]

    if value_cols:
        long = df.melt(id_vars=id_cols, value_vars=value_cols,
                        var_name="variable", value_name="value")
    else:
        # Might already be long format
        long = df.copy()
        if "value" not in long.columns:
            long["value"] = long.iloc[:, -1]
        if "variable" not in long.columns:
            long["variable"] = label

    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    long = long.dropna(subset=["value"])
    long["source_label"] = label

    # Units
    if "burned" in label or "BA" in label:
        long["units"] = "ha_per_month"
    elif "C_" in label or "carbon" in label:
        long["units"] = "TgC_per_month"
    else:
        long["units"] = "Tg_per_month"

    return long


def main() -> Path:
    raw_dir = _find_raw_dir()
    csv_files = sorted(raw_dir.glob("gfed5_*_*.csv"))

    if not csv_files:
        raise FileNotFoundError(f"No GFED CSVs in {raw_dir}; run L69 first.")

    frames = []
    for cf in csv_files:
        # Parse label from filename
        fname = cf.name.lower()
        if "burned" in fname or "ba" in fname:
            label = "burned_area"
        elif "c_emissions" in fname or "_c_" in fname:
            label = "carbon_emissions"
        elif "emissions" in fname:
            label = "species_emissions"
        else:
            label = "gfed_data"

        try:
            parsed = _parse_gfed_csv(cf, label)
            frames.append(parsed)
            print(f"[P69]   {cf.name}: {len(parsed):,} rows")
        except Exception as e:
            print(f"[P69] WARNING: {cf.name} parse failed: {e}")

    if not frames:
        raise RuntimeError("No GFED CSVs parsed. Manual download may be needed.")

    combined = pd.concat(frames, ignore_index=True)

    # Ensure date columns
    if "date" in combined.columns:
        combined["year"] = combined["year"].fillna(
            pd.to_datetime(combined["date"], utc=True).dt.year
        )
        combined["month"] = combined["month"].fillna(
            pd.to_datetime(combined["date"], utc=True).dt.month
        )
    elif "year" in combined.columns:
        combined["date"] = pd.to_datetime(
            combined["year"].astype(str) + "-01-01", utc=True
        )

    combined = combined.sort_values(
        ["date"] if "date" in combined.columns else combined.columns[0]
    ).reset_index(drop=True)

    n_vars = combined["variable"].nunique() if "variable" in combined.columns else 1
    yr_min = int(combined["year"].min()) if "year" in combined.columns else "?"
    yr_max = int(combined["year"].max()) if "year" in combined.columns else "?"
    print(f"[P69] combined: {len(combined):,} rows, {n_vars} variables, {yr_min}-{yr_max}")

    combined = attach_provenance_columns(combined, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    combined.to_parquet(out_path, index=False)
    print(f"[P69] wrote {out_path}  ({len(combined):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=csv_files,
        out_path=out_path,
        n_rows=len(combined),
        notes="GFED5 global fire emissions summary tables. "
              "Burned area, carbon emissions, species emissions. "
              "Global + regional monthly totals. 1997-2022 final, 2023+ beta. "
              "Full grids (SFTP-only, ~100GB) not included.",
    )
    return out_path


if __name__ == "__main__":
    main()