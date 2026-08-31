# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P35 — Process GLODAPv2.2023 Merged Master File into surface-temperature annual parquet.

Input:  data/raw/glodap/GLODAPv2.2023_Merged_Master_<date>.csv
Output: data/processed/glodap_surface_temp_annual.parquet

Schema:
    year                 : int
    temp_c               : float (mean surface temperature, deg C)
    n_samples            : int (count of surface samples per year)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "GLODAP"
SERIES_ID = "glodap_surface_temp_annual"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "glodap"
    candidates = sorted(raw_dir.glob("GLODAPv2.2023_Merged_Master_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No GLODAP CSV in {raw_dir}; run L35 first.")
    return candidates[-1]


def _parse_glodap_surface_temp(path: Path) -> pd.DataFrame:
    """Extract near-surface (<10m depth) temperature by year from GLODAP bottle data."""
    print(f"[P35] reading large CSV (853 MB) — this may take a minute...")

    # GLODAP columns: G2cruise, G2station, G2type, G2year, G2month, G2day,
    # G2latitude, G2longitude, G2depth, G2temperature, G2salinity, ...
    # We only need a few columns to keep memory usage low
    usecols = None
    try:
        # Try to peek at columns first
        sample = pd.read_csv(path, nrows=5, low_memory=False)
        # Find depth and temperature columns (various naming conventions)
        depth_col = None
        temp_col = None
        year_col = None
        for c in sample.columns:
            cl = c.lower()
            if "depth" in cl and depth_col is None:
                depth_col = c
            if any(t in cl for t in ["temperature", "temp"]) and temp_col is None:
                temp_col = c
            if "year" in cl and year_col is None:
                year_col = c
        if depth_col is None or temp_col is None or year_col is None:
            # Fall back to known GLODAP naming
            depth_col = depth_col or "G2depth"
            temp_col = temp_col or "G2temperature"
            year_col = year_col or "G2year"
        usecols = [year_col, depth_col, temp_col]
        print(f"[P35] using columns: year={year_col}, depth={depth_col}, temp={temp_col}")
    except Exception:
        # Default GLODAP column names
        usecols = ["G2year", "G2depth", "G2temperature"]
        print(f"[P35] using default GLODAP columns: {usecols}")

    # Read only needed columns
    chunks = []
    for chunk in pd.read_csv(path, usecols=usecols, chunksize=500_000, low_memory=False,
                              na_values=["-9999", "-999.0", "NaN", ""]):
        # Rename for consistency
        col_map = {chunk.columns[0]: "year", chunk.columns[1]: "depth", chunk.columns[2]: "temp"}
        chunk = chunk.rename(columns=col_map)
        # Filter to surface samples (top 10m) and valid temperatures
        chunk = chunk[
            (chunk["depth"].between(-10, 10)) &
            (chunk["temp"].notna()) &
            (chunk["temp"].between(-5, 50))
        ]
        if len(chunk) > 0:
            chunks.append(chunk[["year", "temp"]])

    if not chunks:
        raise RuntimeError("No valid surface temperature samples found in GLODAP data")

    surface = pd.concat(chunks, ignore_index=True)
    print(f"[P35] {len(surface):,} surface samples (depth 0-10m)")

    # Annual means
    annual = surface.groupby("year").agg(
        temp_c=("temp", "mean"),
        n_samples=("temp", "count"),
    ).reset_index()
    annual["year"] = annual["year"].astype(int)
    annual = annual.sort_values("year").reset_index(drop=True)
    return annual[["year", "temp_c", "n_samples"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P35] reading {raw_path.name}")
    df = _parse_glodap_surface_temp(raw_path)
    print(f"[P35] parsed {len(df):,} annual rows "
          f"(range: {df['year'].min()} -> {df['year'].max()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P35] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Near-surface (0-10m) temperature annual means from GLODAPv2.2023 bottle data; deg C",
    )
    return out_path


if __name__ == "__main__":
    main()