# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L50 -- Load GPCC Full Data Monthly v2022 (DWD gauge-based precipitation).

Source: Global Precipitation Climatology Centre, Deutscher Wetterdienst.
URL: https://opendata.dwd.de/climate_environment/GPCC/full_data_monthly_v2022/25/

Decade-by-decade NetCDF chunks (1891-2020, 0.25deg). Loader concatenates
via xarray.open_mfdataset, computes global mean time series, saves parquet.
"""

from __future__ import annotations
import datetime as dt
import sys
import tempfile
import gzip
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import xarray as xr
from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "GPCC"
BASE_URL = "https://opendata.dwd.de/climate_environment/GPCC/full_data_monthly_v2022/25/"
DECADES = [
    (1891, 1900),
    (1901, 1910),
    (1911, 1920),
    (1921, 1930),
    (1931, 1940),
    (1941, 1950),
    (1951, 1960),
    (1961, 1970),
    (1971, 1980),
    (1981, 1990),
    (1991, 2000),
    (2001, 2010),
    (2011, 2020),
]


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gpcc"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"[L50] downloading {len(DECADES)} decade files from GPCC ...")
    decade_paths = []
    total_bytes = 0

    for start, end in DECADES:
        fname = f"full_data_monthly_v2022_{start}_{end}_25.nc.gz"
        url = BASE_URL + fname
        out_nc_gz = raw_dir / fname
        try:
            http_download_to_file(url, out_nc_gz, expected_min_bytes=10000)
            n_bytes = out_nc_gz.stat().st_size
            total_bytes += n_bytes
            print(f"  [L50] {start}-{end}: {n_bytes:,} bytes")
            decade_paths.append(out_nc_gz)
        except Exception as e:
            print(f"  [L50] WARNING: {fname} download failed: {e} -- skipping {start}-{end}")

    if not decade_paths:
        raise RuntimeError("No GPCC decade files downloaded.")

    # Decompress and open with xarray
    print(f"[L50] decompressing {len(decade_paths)} files and opening with xarray ...")
    tmp_dir = Path(tempfile.mkdtemp(prefix="gpcc_"))
    nc_paths = []
    for gz_path in decade_paths:
        nc_path = tmp_dir / gz_path.name.replace(".gz", "")
        try:
            with gzip.open(gz_path, "rb") as f_in:
                nc_path.write_bytes(f_in.read())
            nc_paths.append(nc_path)
        except Exception as e:
            print(f"  [L50] WARNING: decompress {gz_path.name} failed: {e}")

    if not nc_paths:
        raise RuntimeError("No GPCC files decompressed successfully.")

    ds = xr.open_mfdataset([str(p) for p in nc_paths], combine="by_coords")

    # Extract precipitation variable and compute global mean
    precip_var = "precip" if "precip" in ds else list(ds.data_vars)[0]
    da = ds[precip_var]

    # Compute area-weighted global mean using cosine latitude weights
    lat = da["lat"] if "lat" in da.coords else da["latitude"]
    weights = np.cos(np.deg2rad(lat.values))
    weights = weights / weights.sum()
    global_mean = da.weighted(xr.DataArray(weights, dims=lat.dims)).mean(dim=["lat", "lon"])

    dates = pd.to_datetime(global_mean["time"].values)
    values = global_mean.values

    df = pd.DataFrame({"date": dates, "precip_mm_per_day": values})
    df = df.sort_values("date").reset_index(drop=True)

    # Save parquet
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gpcc"
    out_path = out_dir / "gpcc_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L50] saved {out_path}  ({len(df):,} rows, {df['date'].min().date()} -> {df['date'].max().date()})")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=BASE_URL,
        out_path=out_path,
        n_bytes=total_bytes,
        notes=f"Concatenated {len(decade_paths)} decade NetCDFs; "
              f"computed area-weighted global mean (0.25deg). Variable: {precip_var}.",
    )

    # Cleanup temp dir
    for p in nc_paths:
        p.unlink(missing_ok=True)
    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    return out_path


if __name__ == "__main__":
    main()