# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P56 -- Process US Drought Monitor weekly national statistics into tidy parquet.

Input:  data/raw/usdm/usdm_national_weekly.parquet
Output: data/processed/usdm_weekly.parquet

Schema:
    date               : datetime64[ns, UTC]
    year               : int
    week               : int (ISO week)
    pct_area_none      : float (% area no drought)
    pct_area_d0         : float (% area abnormally dry)
    pct_area_d1         : float (% area moderate drought)
    pct_area_d2         : float (% area severe drought)
    pct_area_d3         : float (% area extreme drought)
    pct_area_d4         : float (% area exceptional drought)
    pct_area_d0_d4      : float (% total drought, D0-D4)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "US_DROUGHT_MONITOR"
SERIES_ID = "usdm_weekly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "usdm"
    candidates = sorted(raw_dir.glob("usdm_national_weekly.parquet"))
    if not candidates:
        raise FileNotFoundError(f"No USDM parquet in {raw_dir}; run L56 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P56] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = df["date"].dt.year
    df["week"] = df["date"].dt.isocalendar().week

    # Normalize column names from API
    rename = {}
    for c in df.columns:
        cl = c.lower()
        if "none" in cl:
            rename[c] = "pct_area_none"
        elif "d0" in cl and "d0-d4" not in cl and "d01" not in cl and "d02" not in cl:
            rename[c] = "pct_area_d0"
        elif "d1" in cl and "d10" not in cl:
            rename[c] = "pct_area_d1"
        elif "d2" in cl and "d20" not in cl:
            rename[c] = "pct_area_d2"
        elif "d3" in cl and "d30" not in cl:
            rename[c] = "pct_area_d3"
        elif "d4" in cl and "d40" not in cl:
            rename[c] = "pct_area_d4"
        elif "d0-d4" in cl or "total" in cl:
            rename[c] = "pct_area_d0_d4"
    df = df.rename(columns=rename)

    value_cols = [v for v in rename.values()]
    for c in value_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    df = df.dropna(subset=["date"]).copy()

    keep_cols = ["date", "year", "week"] + [c for c in value_cols if c in df.columns]
    print(f"[P56] processed {len(df):,} weekly records "
          f"({df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])
    out = df[keep_cols + ["source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P56] wrote {out_path}  ({len(out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(out),
        notes="US Drought Monitor national weekly statistics. "
              "Percent area in each drought category for contiguous US. "
              "Categories: None, D0 (abnormally dry), D1 (moderate), D2 (severe), "
              "D3 (extreme), D4 (exceptional). 2000-present.",
    )
    return out_path


if __name__ == "__main__":
    main()