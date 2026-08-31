# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P02 — Process NOAA GlobalTemp v6 raw ASCII into a tidy monthly anomaly parquet.

Input:  data/raw/noaa_globaltemp/aravg_mon_land_ocean_<date>.asc
Output: data/processed/noaa_globaltemp_monthly.parquet

Native baseline:
    NOAA GlobalTemp v6 (aravg.mon.land_ocean.90S.90N) anomalies are reported
    against the 1971-2000 climatology (NOAA's standard reference period for the
    v6 release). Re-baselining to a common period (e.g. 1991-2020) is deferred
    to the M01 merge step.

Raw file format (no header, whitespace-separated):
    Year Month Anomaly TotalErr LowFreqErr HighFreqErr BiasErr DiagErr GlobalErr ...
    Missing value sentinel: -999.000000
    Anomalies are in degrees Celsius (decimal degrees).

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    anomaly_c_native     : float (native baseline 1971-2000, °C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "NOAA_GLOBALTEMP"
SERIES_ID = "noaa_globaltemp_monthly"
MISSING_SENTINEL = -999.0


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "noaa_globaltemp"
    candidates = sorted(raw_dir.glob("aravg_mon_land_ocean_*.asc"))
    if not candidates:
        raise FileNotFoundError(f"No NOAA GlobalTemp raw file in {raw_dir}; run L02 first.")
    return candidates[-1]


def _parse_noaa_asc(path: Path) -> pd.DataFrame:
    """Parse NOAA GlobalTemp v6 monthly ASCII file.

    Columns (positional, whitespace-separated): year, month, anomaly_c, then
    several error-term columns we discard. Missing -> -999.000000.
    """
    df = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        engine="python",
    )
    # Keep first three columns: year, month, anomaly (°C, 1971-2000 baseline)
    df = df.iloc[:, :3].copy()
    df.columns = ["year", "month", "anomaly_c_native"]
    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    df["anomaly_c_native"] = pd.to_numeric(df["anomaly_c_native"], errors="coerce")
    df = df[df["anomaly_c_native"] != MISSING_SENTINEL]
    df = df.dropna(subset=["anomaly_c_native"]).copy()
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P02] reading {raw_path.name}")
    df = _parse_noaa_asc(raw_path)
    print(f"[P02] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P02] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Native baseline 1971-2000 °C (NOAA GlobalTemp v6); re-baseline to 1991-2020 at M01 merge step",
    )
    return out_path


if __name__ == "__main__":
    main()
