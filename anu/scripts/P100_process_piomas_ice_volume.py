# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P100 — Process PIOMAS sea ice volume into monthly + daily time series.

Input:  data/raw/piomas/piomas_vol_monthly_*.csv and/or
        data/raw/piomas/piomas_vol_daily_*.dat.gz
Output: data/processed/piomas_ice_volume.parquet

Schema (monthly):
    date                : datetime64[ns, UTC]  (month start)
    year                : int
    month               : int (1-12)
    volume_1000km3      : float  (total Arctic sea ice volume, 10^3 km^3)
    source_id, extracted_at, processed_at  (provenance stamps)

Method:
    - Prefers the monthly CSV (cleaner, pre-processed by APL)
    - Falls back to parsing the daily .dat.gz (fixed-width ASCII)
    - For daily: aggregates to monthly means
"""

from __future__ import annotations
import gzip
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "PIOMAS_ICE_VOLUME"
SERIES_ID = "piomas_ice_volume"


def _find_raw_files(raw_dir: Path) -> tuple[Path | None, Path | None]:
    """Return (monthly_csv_path, daily_dat_gz_path) — either may be None."""
    monthly = sorted(raw_dir.glob("piomas_vol_monthly_*.csv"))
    daily = sorted(raw_dir.glob("piomas_vol_daily_*.dat.gz"))
    return (monthly[-1] if monthly else None,
            daily[-1] if daily else None)


def _parse_monthly_csv(path: Path) -> pd.DataFrame:
    """Parse PIOMAS monthly CSV.

    Expected format: Year, 1, 2, ..., 12  (monthly volume in 10^3 km^3)
    or: Year, Month, Volume
    """
    df = pd.read_csv(path)
    print(f"[P100] monthly CSV columns: {list(df.columns)}")
    print(f"[P100] monthly CSV first rows:\n{df.head(2)}")

    # Detect format
    col_0 = str(df.columns[0]).lower()
    col_1 = str(df.columns[1]).lower() if len(df.columns) > 1 else ""

    # Map month names to numbers
    MONTH_MAP = {
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
    }
    month_cols_mapped = [c for c in df.columns[1:] 
                         if str(c).strip().lower()[:3] in MONTH_MAP]
    # Format A: Year, 1, 2, ..., 12 (wide) OR Year, Jan, Feb, ..., Dec
    if col_1.isdigit() or month_cols_mapped or any(str(c).strip().isdigit() for c in df.columns[1:] if pd.notna(c)):
        year_col = df.columns[0]
        # Determine month columns (numeric or named)
        if month_cols_mapped:
            month_cols = month_cols_mapped
        else:
            month_cols = [c for c in df.columns[1:] if str(c).strip().isdigit()]
        df_long = df.melt(id_vars=[year_col], value_vars=month_cols,
                          var_name="month", value_name="volume_1000km3")
        df_long["year"] = pd.to_numeric(df_long[year_col], errors="coerce")
        # Convert month names to numbers
        if month_cols_mapped:
            df_long["month"] = df_long["month"].str.strip().str.lower().str[:3].map(MONTH_MAP)
        else:
            df_long["month"] = pd.to_numeric(df_long["month"], errors="coerce").astype(int)
        df_long["date"] = pd.to_datetime(
            df_long["year"].astype("Int64").astype(str) + "-"
            + df_long["month"].astype(str).str.zfill(2) + "-01",
            utc=True,
        )
    else:
        # Format B: Year, Month, Volume (long)
        # Find year, month, value columns by name heuristic
        yc = None
        mc = None
        vc = None
        for c in df.columns:
            cl = str(c).lower().strip()
            if "year" in cl and yc is None:
                yc = c
            elif "month" in cl and mc is None:
                mc = c
            elif any(k in cl for k in ("volume", "vol", "value")):
                vc = c
        if vc is None:
            # Last numeric column
            numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
            vc = numeric[-1] if numeric else df.columns[-1]
        if yc is None:
            yc = df.columns[0]
        if mc is None:
            mc = df.columns[1]

        df_long = df.rename(columns={yc: "year", mc: "month", vc: "volume_1000km3"})
        df_long["year"] = pd.to_numeric(df_long["year"], errors="coerce")
        df_long["month"] = pd.to_numeric(df_long["month"], errors="coerce").astype(int)
        df_long["date"] = pd.to_datetime(
            df_long["year"].astype("Int64").astype(str) + "-"
            + df_long["month"].astype(str).str.zfill(2) + "-01",
            utc=True,
        )

    df_long["volume_1000km3"] = pd.to_numeric(df_long["volume_1000km3"], errors="coerce")
    df_long = df_long.dropna(subset=["volume_1000km3", "date"]).copy()
    df_long = df_long.sort_values("date").reset_index(drop=True)
    return df_long[["date", "year", "month", "volume_1000km3"]]


def _parse_daily_dat_gz(path: Path) -> pd.DataFrame:
    """Parse PIOMAS daily volume .dat.gz (fixed-width ASCII).

    Expected format: lines with YYYY MM DD volume (space-separated).
    Volume units: 10^3 km^3.
    """
    rows = []
    with gzip.open(path, "rt", encoding="ascii", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("Year"):
                continue
            parts = line.split()
            if len(parts) < 4:
                continue
            try:
                yr = int(parts[0])
                mo = int(parts[1])
                dy = int(parts[2])
                vol = float(parts[3])
                if 1978 <= yr <= 2030 and 1 <= mo <= 12 and 1 <= dy <= 31:
                    rows.append({
                        "date": pd.Timestamp(year=yr, month=mo, day=dy, tz="UTC"),
                        "year": yr,
                        "month": mo,
                        "day": dy,
                        "volume_1000km3": vol,
                    })
            except (ValueError, IndexError):
                continue

    if not rows:
        raise RuntimeError(f"No valid daily records found in {path}")

    df = pd.DataFrame(rows)
    # Aggregate to monthly means
    monthly = df.groupby(["year", "month"]).agg(
        volume_1000km3=("volume_1000km3", "mean"),
        n_days=("day", "count"),
    ).reset_index()
    monthly["date"] = pd.to_datetime(
        monthly["year"].astype(str) + "-" + monthly["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    monthly = monthly.sort_values("date").reset_index(drop=True)
    return monthly[["date", "year", "month", "volume_1000km3"]]


def main() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "piomas"
    monthly_path, daily_path = _find_raw_files(raw_dir)

    if monthly_path is not None:
        print(f"[P100] using monthly CSV: {monthly_path.name}")
        df = _parse_monthly_csv(monthly_path)
    elif daily_path is not None:
        print(f"[P100] using daily .dat.gz: {daily_path.name}")
        df = _parse_daily_dat_gz(daily_path)
    else:
        raise FileNotFoundError(f"No PIOMAS files in {raw_dir}; run L45 first.")

    print(f"[P100] parsed {len(df):,} monthly rows "
          f"({df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P100] wrote {out_path}  ({len(df):,} rows)")

    in_paths = [p for p in (monthly_path, daily_path) if p is not None]
    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=in_paths,
        out_path=out_path,
        n_rows=len(df),
        notes="PIOMAS v2.1 Arctic sea ice volume (monthly mean, 10^3 km^3). "
              "Model assimilated product, not direct observation.",
    )
    return out_path


if __name__ == "__main__":
    main()