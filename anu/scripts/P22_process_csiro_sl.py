# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P22 — Process CSIRO/ACECRC altimetry GMSL into a tidy monthly parquet.

Input:  data/raw/csiro_sl/csiro_altimetry_gmsl_<date>.nc
Output: data/processed/csiro_gmsl_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    gmsl_mm              : float (global mean sea level, mm, with GIA/IB/seasonal corrections)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "CSIRO_SL"
SERIES_ID = "csiro_gmsl_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "csiro_sl"
    candidates = sorted(raw_dir.glob("csiro_altimetry_gmsl_*.nc"))
    if not candidates:
        raise FileNotFoundError(f"No CSIRO SL NetCDF in {raw_dir}; run L22 first.")
    return candidates[-1]


def _parse_csiro_gmsl(path: Path) -> pd.DataFrame:
    """CSIRO altimetry NetCDF: gridded SLA + GMSL time series embedded."""
    ds = xr.open_dataset(path, decode_times=True)

    # Find the GMSL variable (usually 'sea_level' or 'gmsl' or an ancillary var)
    gmsl_var = None
    for v in ["gmsl", "sea_level", "sla_gmsl", "global_mean_sea_level"]:
        if v in ds.data_vars:
            gmsl_var = v
            break
    if gmsl_var is None:
        # Try to find a 1D (time) variable that isn't time itself
        for v in ds.data_vars:
            if ds[v].ndim == 1 and v not in ("time", "time_bnds", "nv"):
                gmsl_var = v
                break
    if gmsl_var is None:
        raise KeyError(f"Could not identify GMSL variable in {path}. Available vars: {list(ds.data_vars)}")

    gmsl = ds[gmsl_var].values
    if isinstance(gmsl, np.ma.MaskedArray):
        gmsl = gmsl.filled(np.nan)

    time_vals = pd.to_datetime(ds["time"].values)
    if time_vals.tz is None:
        time_vals = time_vals.tz_localize("UTC")

    df = pd.DataFrame({
        "date": time_vals,
        "gmsl_mm": gmsl.astype(float),
    })
    df["date"] = df["date"].dt.to_period("M").dt.to_timestamp()
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df = df.dropna(subset=["gmsl_mm"]).sort_values("date").reset_index(drop=True)

    ds.close()
    return df[["date", "year", "month", "gmsl_mm"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P22] reading {raw_path.name}")
    df = _parse_csiro_gmsl(raw_path)
    print(f"[P22] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P22] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="CSIRO altimetry GMSL (IB corrected, seasonal removed, GIA corrected); mm relative to reference",
    )
    return out_path


if __name__ == "__main__":
    main()