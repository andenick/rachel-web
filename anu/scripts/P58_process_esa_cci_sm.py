# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P58 -- Process ESA CCI Soil Moisture daily data into tidy parquet.

Input:  data/raw/esa_cci_sm/esa_cci_sm_global_mean_daily.parquet
Output: data/processed/esa_cci_sm_daily.parquet

Schema:
    date              : datetime64[ns, UTC]
    year              : int
    month             : int (1-12)
    sm_m3m3           : float (volumetric soil moisture m3/m3)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "ESA_CCI_SM"
SERIES_ID = "esa_cci_sm_daily"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "esa_cci_sm"
    candidates = sorted(raw_dir.glob("esa_cci_sm_global_mean_daily.parquet"))
    if not candidates:
        alt = sorted(raw_dir.glob("esa_cci_sm_access_note.parquet"))
        if alt:
            raise FileNotFoundError(
                f"ESA CCI SM has access note only in {raw_dir}; "
                "full download not yet automated. Check L58."
            )
        raise FileNotFoundError(f"No ESA CCI SM parquet in {raw_dir}; run L58 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P58] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["sm_m3m3"] = pd.to_numeric(df["sm_m3m3"], errors="coerce")
    df = df.dropna(subset=["sm_m3m3"]).copy()

    print(f"[P58] processed {len(df):,} daily records "
          f"({df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])
    out = df[["date", "year", "month", "sm_m3m3",
              "source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P58] wrote {out_path}  ({len(out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(out),
        notes="ESA CCI SM v09.2 COMBINED. Daily volumetric soil moisture (m3/m3). "
              "Area-weighted global mean at 0.25deg. CEDA archive. 1978-present.",
    )
    return out_path


if __name__ == "__main__":
    main()