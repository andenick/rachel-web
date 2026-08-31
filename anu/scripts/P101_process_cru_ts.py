# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P101 -- Process CRU TS v4.09 global mean monthly precipitation into tidy parquet.

Input:  data/raw/cru_ts/cru_ts_global_mean_monthly.parquet
Output: data/processed/cru_ts_monthly.parquet

Schema:
    date                    : datetime64[ns, UTC] (month start)
    year                    : int
    month                   : int (1-12)
    precip_mm_per_month     : float (global land mean)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "CRU_TS"
SERIES_ID = "cru_ts_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "cru_ts"
    candidates = sorted(raw_dir.glob("cru_ts_global_mean_monthly.parquet"))
    if not candidates:
        raise FileNotFoundError(f"No CRU TS parquet in {raw_dir}; run L51 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P101] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["precip_mm_per_month"] = pd.to_numeric(df["precip_mm_per_month"], errors="coerce")
    df = df.dropna(subset=["precip_mm_per_month"]).copy()

    print(f"[P101] processed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])
    out = df[["date", "year", "month", "precip_mm_per_month",
              "source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P101] wrote {out_path}  ({len(out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(out),
        notes="CRU TS v4.09 pre (precipitation, mm/month). "
              "Area-weighted global land mean at 0.5deg. 1901-2024.",
    )
    return out_path


if __name__ == "__main__":
    main()