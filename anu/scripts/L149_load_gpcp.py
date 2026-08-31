# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L149 -- Load GPCP v2.3 monthly precipitation (NOAA PSL / NASA).

Source: Global Precipitation Climatology Project, v2.3.
URL: https://downloads.psl.noaa.gov/Datasets/gpcp/precip.mon.mean.nc

Single ~500 MB NetCDF. Computes global mean, saves parquet.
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


SOURCE_ID = "GPCP"
GPCP_URL = "https://downloads.psl.noaa.gov/Datasets/gpcp/precip.mon.mean.nc"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gpcp"
    raw_dir.mkdir(parents=True, exist_ok=True)

    nc_path = raw_dir / "precip.mon.mean.nc"
    print(f"[L149] downloading {GPCP_URL}")
    http_download_to_file(GPCP_URL, nc_path, expected_min_bytes=100_000)
    n_bytes = nc_path.stat().st_size
    print(f"[L149] downloaded {n_bytes:,} bytes ({n_bytes / 1e6:.1f} MB)")

    ds = xr.open_dataset(str(nc_path))
    da = ds["precip"]

    # Area-weighted global mean (2.5deg regular lat/lon)
    lat = da["lat"]
    weights = np.cos(np.deg2rad(lat.values))
    weights = weights / weights.sum()
    global_mean = da.weighted(xr.DataArray(weights, dims=["lat"])).mean(dim=["lat", "lon"])

    dates = pd.to_datetime(global_mean["time"].values)
    values = global_mean.values

    df = pd.DataFrame({"date": dates, "precip_mm_per_day": values})
    df = df.sort_values("date").reset_index(drop=True)

    out_path = raw_dir / "gpcp_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L149] saved {out_path}  ({len(df):,} rows, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=GPCP_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        notes="GPCP v2.3 monthly precip (mm/day). "
              "Area-weighted global mean at 2.5deg. 1979-present.",
    )
    return out_path


if __name__ == "__main__":
    main()