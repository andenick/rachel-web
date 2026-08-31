# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P45 -- Process Cowtan & Way v2 Kriging-Infilled HadCRUT4 TXT into tidy monthly anomaly parquet.

Input:  data/raw/cowtan_way/had4_krig_v2_0_0_<date>.txt
Output: data/processed/cowtan_way_monthly.parquet

Native baseline: 1961-1990 (HadCRUT4 standard reference period)
Units: degrees Celsius anomaly

Raw file format (5-column space-delimited):
    decimal_year  anomaly  coverage_unc  ensemble_unc  combined_unc
    1850.042      -0.788   0.178         0.172         0.048
    ...

The decimal year encodes month: 1850.042 = Jan, 1850.125 = Feb, etc.
(Each month is ~0.08333... years apart.)

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    anomaly_c_native     : float (native HadCRUT4 baseline, deg C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "COWTAN_WAY"
SERIES_ID = "cowtan_way_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "cowtan_way"
    candidates = sorted(raw_dir.glob("had4_krig_v2_0_0_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No Cowtan & Way raw file in {raw_dir}; run L45 first.")
    return candidates[-1]


def _decimal_year_to_date(decimal_year: float) -> pd.Timestamp:
    """Convert decimal year (e.g. 1850.042) to pandas Timestamp.

    1850.042 = approximately mid-January 1850.
    Approach: year = int(decimal_year), fraction = remainder.
    Month ~ floor(fraction * 12) + 1, capped at 12.
    """
    yr = int(decimal_year)
    frac = decimal_year - yr
    # Cowtan & Way: values are placed mid-month; 1850.042 -> Jan (month 1)
    mo = int(np.floor(frac * 12)) + 1
    mo = max(1, min(12, mo))
    return pd.Timestamp(year=yr, month=mo, day=1, tz="utc")


def _parse_cowtan_way_txt(path: Path) -> pd.DataFrame:
    """Parse 5-column space-delimited Cowtan & Way file."""
    df = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=["decimal_year", "anomaly", "coverage_unc", "ensemble_unc", "combined_unc"],
        engine="python",
        na_values=["NaN"],
    )
    df["anomaly_c_native"] = pd.to_numeric(df["anomaly"], errors="coerce")
    df = df.dropna(subset=["anomaly_c_native"]).copy()
    df["date"] = df["decimal_year"].apply(_decimal_year_to_date)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P45] reading {raw_path.name}")
    df = _parse_cowtan_way_txt(raw_path)
    print(f"[P45] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P45] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes=(
            "Cowtan & Way v2 kriging-infilled HadCRUT4, native 1961-1990 baseline (deg C). "
            "Static dataset 1850-2018. Method reference for infilled temperature records."
        ),
    )
    return out_path


if __name__ == "__main__":
    main()