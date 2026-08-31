# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P68 -- Process HadEX3 global climate extremes indices into tidy parquet.

Input:  data/raw/hadex3/hadex3_global_mean_monthly.parquet (from L68)
Output: data/processed/hadex3_indices_monthly.parquet

Schema:
    date, year, month, index, global_mean_value, units,
    source_id, extracted_at, processed_at

HadEX3 indices include temperature and precipitation extremes
(TXx, TNn, TN10p, TX90p, Rx5day, CDD, CWD, etc.).
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "HADEX3"
SERIES_ID = "hadex3_indices_monthly"

# Known units for common ETCCDI indices
INDEX_UNITS = {
    "TXx": "degC", "TNx": "degC", "TXn": "degC", "TNn": "degC",
    "TX10p": "percent", "TN10p": "percent", "TX90p": "percent", "TN90p": "percent",
    "DTR": "degC",
    "RX1day": "mm", "Rx1day": "mm", "RX5day": "mm", "Rx5day": "mm",
    "CDD": "days", "CWD": "days", "CSDI": "days", "WSDI": "days",
    "SDII": "mm_per_day",
    "PRCPTOT": "mm", "R10mm": "days", "R20mm": "days", "R95p": "mm",
    "R99p": "mm",
    "GSL": "days", "FD": "days", "ID": "days", "SU": "days", "TR": "days",
}


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "hadex3"
    candidates = sorted(raw_dir.glob("hadex3_global_mean_monthly.parquet"))
    if not candidates:
        raise FileNotFoundError(f"No HadEX3 parquet in {raw_dir}; run L68 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P68] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["global_mean_value"] = pd.to_numeric(df["global_mean_value"], errors="coerce")
    df = df.dropna(subset=["global_mean_value"])

    # Assign units from known index names
    df["units"] = df["index"].map(INDEX_UNITS).fillna("raw")

    n_indices = df["index"].nunique()
    print(f"[P68] processed {len(df):,} rows, {n_indices} indices, "
          f"{df['date'].min().date()} -> {df['date'].max().date()}")

    # List indices found
    for idx in sorted(df["index"].unique()):
        sub = df[df["index"] == idx]
        print(f"[P68]   {idx}: {len(sub):,} obs, "
              f"mean={sub['global_mean_value'].mean():.3f} {INDEX_UNITS.get(idx, 'raw')}")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P68] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes=f"HadEX3 v3.0.4 global mean extreme indices ({n_indices} indices). "
              "ETCCDI + ET-SCI. 1.875x1.25 deg, 1901-2018. "
              "Area-weighted global means.",
    )
    return out_path


if __name__ == "__main__":
    main()