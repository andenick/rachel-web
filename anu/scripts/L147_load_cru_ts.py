# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L147 -- Load CRU TS v4.09 monthly precipitation (UEA Climatic Research Unit).

Source: CRU TS v4.09, UEA CRU / NCAS.
URL: https://crudata.uea.ac.uk/cru/data/hrg/cru_ts_4.09/cruts.2503051245.v4.09/pre/

Downloads gzipped NetCDF, decompresses, computes global land-mean
precipitation time series, saves as parquet.
"""

from __future__ import annotations
import datetime as dt
import sys
import gzip
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import xarray as xr
from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "CRU_TS"
PRE_URL = (
    "https://crudata.uea.ac.uk/cru/data/hrg/cru_ts_4.09/"
    "cruts.2503051245.v4.09/pre/cru_ts4.09.1901.2024.pre.dat.nc.gz"
)


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "cru_ts"
    raw_dir.mkdir(parents=True, exist_ok=True)

    gz_path = raw_dir / "cru_ts4.09.1901.2024.pre.dat.nc.gz"
    print(f"[L147] downloading {PRE_URL}")
    http_download_to_file(PRE_URL, gz_path, expected_min_bytes=100_000)
    n_bytes = gz_path.stat().st_size
    print(f"[L147] downloaded {n_bytes:,} bytes")

    # Decompress
    tmp = Path(tempfile.mktemp(suffix=".nc"))
    with gzip.open(gz_path, "rb") as f_in:
        tmp.write_bytes(f_in.read())
    print(f"[L147] decompressed to {tmp.stat().st_size:,} bytes")

    ds = xr.open_dataset(str(tmp))
    da = ds["pre"]  # precipitation in mm/month

    # Area-weighted global mean (land only)
    lat = da["lat"]
    weights = np.cos(np.deg2rad(lat.values))
    weights = weights / weights.sum()
    global_mean = da.weighted(xr.DataArray(weights, dims=["lat"])).mean(dim=["lat", "lon"])

    dates = pd.to_datetime(global_mean["time"].values)
    values = global_mean.values

    df = pd.DataFrame({"date": dates, "precip_mm_per_month": values})
    df = df.sort_values("date").reset_index(drop=True)

    out_path = raw_dir / "cru_ts_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L147] saved {out_path}  ({len(df):,} rows, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=PRE_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        notes="CRU TS v4.09 pre (precipitation, mm/month). "
              "Area-weighted global land mean at 0.5deg. 1901-2024.",
    )

    tmp.unlink(missing_ok=True)
    return out_path


if __name__ == "__main__":
    main()