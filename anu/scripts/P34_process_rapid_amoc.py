# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P34 — Process RAPID-MOCHA AMOC transport CSV into tidy monthly parquet.

Input:  data/raw/rapid_amoc/moc_transports_12hrly_<date>.csv
Output: data/processed/rapid_amoc_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    moc_sv               : float (MOC transport monthly mean, Sverdrups)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "RAPID_AMOC"
SERIES_ID = "rapid_amoc_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "rapid_amoc"
    candidates = sorted(raw_dir.glob("moc_transports_12hrly_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No RAPID AMOC CSV in {raw_dir}; run L34 first.")
    return candidates[-1]


def _parse_rapid_amoc(path: Path) -> pd.DataFrame:
    """RAPID MOC transport CSV: columns include time, moc_transport, etc."""
    # Try reading with auto-detection first
    try:
        df = pd.read_csv(path, comment="#", na_values=["-999.0", "-9999", "NaN"])
    except Exception:
        df = pd.read_csv(path, comment="#", na_values=["-999.0", "-9999", "NaN"],
                         encoding="latin-1")

    # Detect datetime column
    time_col = None
    for c in ["time", "date", "datetime", "TIME", "Date"]:
        if c in df.columns:
            time_col = c
            break
    if time_col is None:
        # Try first column
        time_col = df.columns[0]

    # Detect MOC transport column
    moc_col = None
    for c in ["moc", "moc_transport", "moc_mar_hc10", "stream_function",
              "MOC", "transport", "moc_mean"]:
        if c in df.columns:
            moc_col = c
            break
    if moc_col is None:
        # Look for a column with "moc" in the name (case-insensitive)
        for c in df.columns:
            if "moc" in c.lower():
                moc_col = c
                break
    if moc_col is None:
        # Use second column as fallback
        numeric_cols = df.select_dtypes(include=["float64", "int64"]).columns
        if len(numeric_cols) >= 2:
            moc_col = numeric_cols[1]
        else:
            raise KeyError(f"Could not identify MOC transport column in {path}. Columns: {list(df.columns)}")

    print(f"[P34] using time_col={time_col}, moc_col={moc_col}")

    df["date"] = pd.to_datetime(df[time_col], utc=True, errors="coerce")
    df["moc_raw"] = pd.to_numeric(df[moc_col], errors="coerce")
    df = df.dropna(subset=["date", "moc_raw"]).copy()

    # Resample to monthly means
    df = df.set_index("date")
    monthly = df["moc_raw"].resample("MS").mean().reset_index()
    monthly.columns = ["date", "moc_sv"]
    monthly["moc_sv"] = monthly["moc_sv"].astype(float)
    monthly["year"] = monthly["date"].dt.year
    monthly["month"] = monthly["date"].dt.month
    monthly = monthly.dropna(subset=["moc_sv"]).sort_values("date").reset_index(drop=True)
    return monthly[["date", "year", "month", "moc_sv"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P34] reading {raw_path.name}")
    df = _parse_rapid_amoc(raw_path)
    print(f"[P34] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P34] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="RAPID-MOCHA AMOC transport at 26.5 N, 12-hourly resampled to monthly means; Sverdrups (1 Sv = 10^6 m3/s)",
    )
    return out_path


if __name__ == "__main__":
    main()