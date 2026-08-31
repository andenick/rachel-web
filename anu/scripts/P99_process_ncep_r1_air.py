# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P99 -- Process NCEP/NCAR R1 monthly surface air temp NetCDF -> global mean time series.

Input:  data/raw/ncep_r1/air.mon.mean_<date>.nc
Output: data/processed/ncep_r1_air_monthly.parquet

Native units: Kelvin (converted to deg C)
Grid: 2.5x2.5 degree global (144 x 73), 1948-2026-03
STATUS: FROZEN -- NCEP R1 production ended March 2026.

The global mean is computed as a cosine-latitude-weighted average.
Only the time series is saved -- the full grid is discarded.

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    anomaly_c_native     : float (global mean surface air temp, deg C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "NCEP_R1_AIR"
SERIES_ID = "ncep_r1_air_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ncep_r1"
    candidates = sorted(raw_dir.glob("air.mon.mean_*.nc"))
    if not candidates:
        raise FileNotFoundError(f"No NCEP R1 raw file in {raw_dir}; run L44 first.")
    return candidates[-1]


def _compute_global_mean_from_netcdf(path: Path) -> pd.DataFrame:
    """Open NCEP R1 air.mon.mean.nc, compute cos-lat-weighted global mean.

    Returns DataFrame with date, year, month, anomaly_c_native (absolute temp in C).
    """
    import xarray as xr

    ds = xr.open_dataset(path)
    # Expected variable: 'air' (time, lat, lon) in Kelvin
    air = ds["air"]

    # Cosine-latitude weights
    lat = ds["lat"].values
    weights = np.cos(np.deg2rad(lat))
    weights = weights / weights.sum()

    # Compute weighted global mean at each time step
    global_mean = air.weighted(xr.DataArray(weights, dims=["lat"])).mean(dim=["lat", "lon"])
    global_mean = global_mean.values  # numpy array, shape (ntime,)

    time_vals = ds["time"].values
    times = pd.DatetimeIndex(time_vals)

    df = pd.DataFrame({
        "date": times,
        "anomaly_c_native": global_mean - 273.15,  # Kelvin -> Celsius
    })
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df = df.dropna(subset=["anomaly_c_native"]).copy()
    df = df.sort_values("date").reset_index(drop=True)

    ds.close()
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P99] reading {raw_path.name} (NetCDF)")
    df = _compute_global_mean_from_netcdf(raw_path)
    print(f"[P99] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P99] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes=(
            "NCEP/NCAR R1 global mean surface air temperature (cos-lat weighted), "
            "Kelvin converted to deg C. FROZEN ARCHIVE -- ended March 2026. "
            "No baseline normalization applied (absolute temperature)."
        ),
    )
    return out_path


if __name__ == "__main__":
    main()