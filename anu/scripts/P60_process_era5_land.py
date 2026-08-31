# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P60 -- Process ERA5-Land monthly means into tidy parquet.

Input:  data/raw/era5_land/era5_land_monthly_{variable}.nc
Output: data/processed/era5_land_monthly.parquet

Schema:
    date                    : datetime64[ns, UTC] (month start)
    year                    : int
    month                   : int (1-12)
    total_precipitation     : float (global land mean)
    source_id, extracted_at, processed_at  (provenance stamps)

NOTE: ERA5-Land uses CDS API. Data downloaded by L60.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "ERA5_LAND_MONTHLY"
SERIES_ID = "era5_land_monthly"


def _find_latest_raw(variable: str = "total_precipitation") -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "era5_land"
    candidates = sorted(raw_dir.glob(f"era5_land_{variable}_global_mean_monthly.parquet"))
    if not candidates:
        alt = sorted(raw_dir.glob("era5_land_*note*.parquet"))
        if alt:
            raise FileNotFoundError(
                f"ERA5-Land has access note only in {raw_dir}; "
                "CDS API download may have failed. Check L60."
            )
        raise FileNotFoundError(f"No ERA5-Land parquet in {raw_dir}; run L60 first.")
    return candidates[-1]


def main(variable: str = "total_precipitation") -> Path:
    raw_path = _find_latest_raw(variable)
    print(f"[P60] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df[variable] = pd.to_numeric(df[variable], errors="coerce")
    df = df.dropna(subset=[variable]).copy()

    print(f"[P60] processed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])
    out = df[["date", "year", "month", variable,
              "source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P60] wrote {out_path}  ({len(out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(out),
        notes=f"ERA5-Land monthly means, variable: {variable}. "
              "Area-weighted global land mean at 0.1deg. "
              "CDS API via cdsapi. 1950-present. Copernicus License.",
    )
    return out_path


if __name__ == "__main__":
    var = "total_precipitation"
    for arg in sys.argv[1:]:
        if arg.startswith("--variable="):
            var = arg.split("=")[1]
    main(variable=var)