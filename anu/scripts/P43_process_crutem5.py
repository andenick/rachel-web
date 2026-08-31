# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P43 -- Process CRUTEM5 v5.1.0.0 global mean CSV into tidy monthly anomaly parquet.

Input:  data/raw/crutem5/CRUTEM.5.1.0.0.global_monthly_<date>.csv
Output: data/processed/crutem5_monthly.parquet

Native baseline: 1961-1990 (CRUTEM5 standard reference period)
Units: degrees Celsius anomaly

CRUTEM5 CSV format:
    time,anomaly,upper_confidence,lower_confidence
    1850-01-15,...,...,...
    ...

Schema:
    date             : datetime64[ns, UTC]  (month start)
    anomaly_c_native : float (native baseline 1961-1990, deg C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "CRUTEM5"
SERIES_ID = "crutem5_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "crutem5"
    candidates = sorted(raw_dir.glob("CRUTEM.5.1.0.0.global_monthly_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No CRUTEM5 raw file in {raw_dir}; run L43 first.")
    return candidates[-1]


def _parse_crutem5_csv(path: Path) -> pd.DataFrame:
    """Parse CRUTEM5 global monthly summary CSV.

    Columns: Time (YYYY-MM), Anomaly (deg C), Lower confidence limit (2.5%),
             Upper confidence limit (97.5%)
    """
    df = pd.read_csv(path)
    col_time = [c for c in df.columns if c.strip().lower() == "time"][0]
    col_anom = [c for c in df.columns if "anomaly" in c.lower()][0]
    df["date"] = pd.to_datetime(df[col_time], utc=True)
    df["anomaly_c_native"] = pd.to_numeric(df[col_anom], errors="coerce")
    df = df.dropna(subset=["anomaly_c_native"]).copy()
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P43] reading {raw_path.name}")
    df = _parse_crutem5_csv(raw_path)
    print(f"[P43] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P43] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="CRUTEM5 v5.1.0.0 land-only global mean, native 1961-1990 baseline (deg C). Land-only complement to HadCRUT5.",
    )
    return out_path


if __name__ == "__main__":
    main()