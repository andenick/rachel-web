# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P03 — Process HadCRUT5 v5.1.0.0 raw CSV into a tidy monthly anomaly parquet.

Input:  data/raw/hadcrut5/HadCRUT5_global_monthly_<date>.csv
Output: data/processed/hadcrut5_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    anomaly_c_native     : float (native baseline 1961-1990, °C)
    source_id, extracted_at, processed_at  (provenance stamps)

Native baseline: 1961-1990 (per Met Office Hadley Centre / CRU specification for
HadCRUT5 v5.1.0.0 global monthly analysis). Re-baseline to 1991-2020 at M01
merge step for cross-source comparability.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "HadCRUT5"
SERIES_ID = "hadcrut5_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "hadcrut5"
    candidates = sorted(raw_dir.glob("HadCRUT5_global_monthly_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No HadCRUT5 raw file in {raw_dir}; run L03 first.")
    return candidates[-1]


def _parse_hadcrut5_csv(path: Path) -> pd.DataFrame:
    """HadCRUT5 global monthly CSV.

    Columns: Time (YYYY-MM), Anomaly (deg C), Lower confidence limit (2.5%),
             Upper confidence limit (97.5%).
    Values are anomalies in °C vs the 1961-1990 baseline.
    """
    df = pd.read_csv(path)
    df = df.rename(columns={
        "Time": "time",
        "Anomaly (deg C)": "anomaly_c_raw",
    })
    df["date"] = pd.to_datetime(df["time"] + "-01", utc=True, format="%Y-%m-%d")
    df["year"] = df["date"].dt.year.astype(int)
    df["month"] = df["date"].dt.month.astype(int)
    df["anomaly_c_native"] = pd.to_numeric(df["anomaly_c_raw"], errors="coerce")
    df = df.dropna(subset=["anomaly_c_native"]).copy()
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P03] reading {raw_path.name}")
    df = _parse_hadcrut5_csv(raw_path)
    print(f"[P03] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P03] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Native baseline 1961-1990 °C; re-baseline to 1991-2020 at M01 merge step",
    )
    return out_path


if __name__ == "__main__":
    main()
