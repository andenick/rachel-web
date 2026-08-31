# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P54 -- Process Rutgers NH snow cover weekly data into tidy parquet.

Input:  data/raw/rutgers_snow/rutgers_nh_snow_weekly.parquet
Output: data/processed/rutgers_snow_weekly.parquet

Schema:
    date               : datetime64[ns, UTC] (approximate mid-week)
    year               : int
    week               : int (1-53)
    snow_area_km2      : float (NH snow cover area)
    snow_area_Mkm2     : float (millions of km2, more interpretable)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "RUTGERS_SNOW"
SERIES_ID = "rutgers_snow_weekly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "rutgers_snow"
    candidates = sorted(raw_dir.glob("rutgers_nh_snow_weekly.parquet"))
    if not candidates:
        raise FileNotFoundError(f"No Rutgers Snow parquet in {raw_dir}; run L54 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P54] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["week"] = pd.to_numeric(df["week"], errors="coerce")
    df["snow_area_km2"] = pd.to_numeric(df["snow_area_km2"], errors="coerce")
    df["snow_area_Mkm2"] = df["snow_area_km2"] / 1e6

    df = df.dropna(subset=["date", "snow_area_km2"]).copy()

    print(f"[P54] processed {len(df):,} weekly records "
          f"(range: {df['year'].min():.0f}-{df['year'].max():.0f})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])
    out = df[["date", "year", "week", "snow_area_km2", "snow_area_Mkm2",
              "source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P54] wrote {out_path}  ({len(out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(out),
        notes="Rutgers NH Snow Cover CDR v01r01. Weekly area in km2. "
              "snow_area_Mkm2 = area / 1e6 for interpretability. 1966-present.",
    )
    return out_path


if __name__ == "__main__":
    main()