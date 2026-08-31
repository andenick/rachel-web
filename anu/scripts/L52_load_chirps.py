# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L52 -- Load CHIRPS v3.0 monthly precipitation (UCSB Climate Hazards Center).

Source: CHIRPS v3.0, CHC UCSB.
URL: https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/netcdf/

~8.3 GB single NetCDF file. Default behaviour: compute global mean time
series via xarray (streaming). Use --full to save the entire gridded dataset.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import xarray as xr
from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "CHIRPS"
CHIRPS_URL = (
    "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/"
    "monthly/global/netcdf/chirps-v3.0.monthly.nc"
)


def main(full: bool = False) -> Path:
    """
    Parameters
    ----------
    full : bool
        If True, keep the full NetCDF file. Default: global-mean time series only.
    """
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "chirps"
    raw_dir.mkdir(parents=True, exist_ok=True)

    nc_path = raw_dir / "chirps-v3.0.monthly.nc"

    print(f"[L52] downloading CHIRPS v3.0 monthly (~8.3 GB) ...")
    http_download_to_file(CHIRPS_URL, nc_path, expected_min_bytes=100_000_000)
    n_bytes = nc_path.stat().st_size
    print(f"[L52] downloaded {n_bytes:,} bytes ({n_bytes / 1e9:.1f} GB)")

    print("[L52] opening with xarray and computing global mean ...")
    ds = xr.open_dataset(str(nc_path), chunks={"time": 12})
    da = ds["precip"]  # CHIRPS variable name

    # Area-weighted mean for 60N-60S
    lat = da["latitude"] if "latitude" in da.coords else da["lat"]
    weights = np.cos(np.deg2rad(lat.values))
    weights = weights / weights.sum()
    global_mean = da.weighted(xr.DataArray(weights, dims=lat.dims)).mean(
        dim=["latitude", "longitude"] if "latitude" in da.dims else ["lat", "lon"]
    )

    dates = pd.to_datetime(global_mean["time"].values)
    values = global_mean.values.compute() if hasattr(global_mean, "compute") else global_mean.values

    df = pd.DataFrame({"date": dates, "precip_mm_per_month": values})
    df = df.sort_values("date").reset_index(drop=True)

    out_path = raw_dir / "chirps_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L52] saved {out_path}  ({len(df):,} rows, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    if not full:
        print("[L52] removing full NetCDF (use L52_load_chirps.main(full=True) to keep)")
        nc_path.unlink()

    stamp_extraction(
        source_id=SOURCE_ID,
        url=CHIRPS_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        notes="CHIRPS v3.0 monthly. Area-weighted 60N-60S mean, 0.05deg native. "
              "Full file ~8.3 GB removed unless --full.",
    )
    return out_path


if __name__ == "__main__":
    full_flag = "--full" in sys.argv
    main(full=full_flag)