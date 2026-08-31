# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P50 -- Process GPCC global mean monthly precipitation into tidy parquet.

Input:  data/raw/gpcc/gpcc_global_mean_monthly.parquet
Output: data/processed/gpcc_monthly.parquet

Schema:
    date                    : datetime64[ns, UTC] (month start)
    year                    : int
    month                   : int (1-12)
    precip_mm_per_day       : float (global land mean)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "GPCC"
SERIES_ID = "gpcc_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gpcc"
    candidates = sorted(raw_dir.glob("gpcc_global_mean_monthly.parquet"))
    if not candidates:
        raise FileNotFoundError(f"No GPCC parquet in {raw_dir}; run L50 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P50] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["precip_mm_per_day"] = pd.to_numeric(df["precip_mm_per_day"], errors="coerce")
    df = df.dropna(subset=["precip_mm_per_day"]).copy()

    print(f"[P50] processed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])
    out = df[["date", "year", "month", "precip_mm_per_day",
              "source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P50] wrote {out_path}  ({len(out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(out),
        notes="GPCC Full Data Monthly v2022, 0.25deg, area-weighted global land mean. "
              "Units: mm/day. 1891-2020.",
    )
    return out_path


if __name__ == "__main__":
    main()