# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P01 — Process NASA GISTEMP v4 raw CSV into a tidy monthly anomaly parquet.

Input:  data/raw/gistemp/GLB.Ts_dSST_<date>.csv
Output: data/processed/gistemp_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    anomaly_c_native     : float (native baseline 1951-1980, °C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "GISTEMP"
SERIES_ID = "gistemp_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gistemp"
    candidates = sorted(raw_dir.glob("GLB.Ts_dSST_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No GISTEMP raw file in {raw_dir}; run L01 first.")
    return candidates[-1]


def _parse_gistemp_csv(path: Path) -> pd.DataFrame:
    """GISTEMP CSV: header row 'Land-Ocean: Global Means', then column headers row.
    Columns: Year, Jan..Dec, J-D, D-N, DJF, MAM, JJA, SON.
    Values are anomalies in °C vs 1951-1980 baseline (decimal degrees, NOT hundredths).
    """
    df = pd.read_csv(path, skiprows=1, na_values=["***", "****"])
    month_cols = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    df = df[["Year"] + month_cols]
    long = df.melt(id_vars=["Year"], var_name="month_name", value_name="anomaly_c_raw")
    month_map = {n: i+1 for i, n in enumerate(month_cols)}
    long["month"] = long["month_name"].map(month_map)
    long["date"] = pd.to_datetime(
        long["Year"].astype(str) + "-" + long["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    long = long.rename(columns={"Year": "year"})
    long["anomaly_c_native"] = pd.to_numeric(long["anomaly_c_raw"], errors="coerce")
    long = long.dropna(subset=["anomaly_c_native"]).copy()
    long = long.sort_values("date").reset_index(drop=True)
    return long[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P01] reading {raw_path.name}")
    df = _parse_gistemp_csv(raw_path)
    print(f"[P01] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P01] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Native baseline 1951-1980 °C; re-baseline to 1991-2020 at M01 merge step",
    )
    return out_path


if __name__ == "__main__":
    main()
