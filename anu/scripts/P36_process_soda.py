# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P36 — Process SODA 3.3.1 ocean reanalysis ERDDAP CSV into tidy monthly parquet.

Input:  data/raw/soda/soda331_temp_surface_<date>.csv
Output: data/processed/soda_temp_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    temp_c               : float (global mean surface temperature, deg C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "SODA"
SERIES_ID = "soda_temp_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "soda"
    candidates = sorted(raw_dir.glob("soda331_temp_surface_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No SODA CSV in {raw_dir}; run L36 first.")
    return candidates[-1]


def _parse_soda_csv(path: Path) -> pd.DataFrame:
    """ERDDAP CSV: columns time, latitude, longitude, depth, temp."""
    # ERDDAP CSVs have two header rows: URL row + units row
    # Row 0: variable names (time, depth, lat, lon, temp)
    # Row 1: units (UTC, m, degrees_north, degrees_east, degrees C)
    # Read row 0 as column names, skip row 1
    col_names = pd.read_csv(path, nrows=0).columns.tolist()
    df = pd.read_csv(path, skiprows=[0, 1], names=col_names, na_values=["NaN", ""])

    # ERDDAP column names may vary; standardize
    col_map = {}
    for c in df.columns:
        cl = c.lower().strip()
        if "time" in cl:
            col_map[c] = "time"
        elif "lat" in cl:
            col_map[c] = "latitude"
        elif "lon" in cl:
            col_map[c] = "longitude"
        elif "temp" in cl:
            col_map[c] = "temp"
    df = df.rename(columns=col_map)

    if "temp" not in df.columns:
        # Use the last numeric column as temperature
        numeric_cols = df.select_dtypes(include=["float64", "int64"]).columns
        if len(numeric_cols) >= 1:
            df["temp"] = df[numeric_cols[-1]]
            print(f"[P36] using column '{numeric_cols[-1]}' as temperature")
        else:
            raise KeyError(f"Could not identify temperature column. Columns: {list(df.columns)}")

    df["date"] = pd.to_datetime(df["time"], utc=True, errors="coerce")
    df["temp"] = pd.to_numeric(df["temp"], errors="coerce")
    df = df.dropna(subset=["date", "temp"])

    # If the CSV has lat/lon columns, compute global mean per time step
    if "latitude" in df.columns and "longitude" in df.columns:
        df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
        df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
        df = df.dropna(subset=["latitude", "longitude"])
        # Area-weighted mean using cosine(latitude)
        df["weight"] = abs(df["latitude"].apply(lambda x: __import__("math").cos(__import__("math").radians(x))))
        wm = df.groupby("date").apply(
            lambda g: (g["temp"] * g["weight"]).sum() / g["weight"].sum()
        ).reset_index(name="temp_c")
    else:
        # Already a single time series
        wm = df.groupby("date")["temp"].mean().reset_index()
        wm.columns = ["date", "temp_c"]

    wm["date"] = wm["date"].dt.to_period("M").dt.to_timestamp()
    wm["year"] = wm["date"].dt.year
    wm["month"] = wm["date"].dt.month
    wm = wm.dropna(subset=["temp_c"]).sort_values("date").reset_index(drop=True)
    return wm[["date", "year", "month", "temp_c"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P36] reading {raw_path.name}")
    df = _parse_soda_csv(raw_path)
    print(f"[P36] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P36] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Area-weighted global mean surface ocean temperature from SODA 3.3.1 ERDDAP subset; deg C",
    )
    return out_path


if __name__ == "__main__":
    main()