# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L55 -- Load SPEIbase v2.9 global drought index (CSIC via DIGITAL.CSIC).

Source: SPEI Global Drought Monitor, CSIC Spain.
STATUS 2026-07: spei.csic.es direct downloads GONE (now web map viewer).
  Migrated to DIGITAL.CSIC repository v2.9 (DOI: 10.20350/digitalCSIC/15470).
  v2.11 not available as direct download; v2.9 covers 1901-2024.
  Bitstream pattern: https://digital.csic.es/bitstream/10261/332007/{N}/spei{XX}.nc
    where N = scale + 2 (e.g., spei12 -> /14/spei12.nc)

Default: downloads spei12.nc (12-month SPEI). Use spei_scale=N for other timescales.
NetCDF4, 0.5deg. Computes global land-mean time series, saves parquet.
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


SOURCE_ID = "SPEI_GLOBAL"
# DIGITAL.CSIC bitstream base for SPEIbase v2.9
# Pattern: base / {scale+2} / spei{scale:02d}.nc
SPEI_BITSTREAM_BASE = "https://digital.csic.es/bitstream/10261/332007"
DEFAULT_SCALE = 12  # 12-month SPEI


def _discover_spei_url(scale: int) -> str:
    """Construct SPEI NetCDF URL from DIGITAL.CSIC bitstream.
    
    DIGITAL.CSIC assigns sequential bitstream IDs. For SPEIbase v2.9:
      spei01 -> /3/spei01.nc, spei02 -> /4/spei02.nc, ..., speiN -> /(N+2)/speiN.nc
    """
    bitstream_id = scale + 2
    return f"{SPEI_BITSTREAM_BASE}/{bitstream_id}/spei{scale:02d}.nc"


def main(spei_scale: int = DEFAULT_SCALE) -> Path:
    if spei_scale < 1 or spei_scale > 48:
        raise ValueError(f"spei_scale must be 1-48, got {spei_scale}")

    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "spei"
    raw_dir.mkdir(parents=True, exist_ok=True)

    url = _discover_spei_url(spei_scale)
    fname = f"spei{spei_scale:02d}.nc"
    nc_path = raw_dir / fname

    print(f"[L55] downloading SPEI-{spei_scale} from DIGITAL.CSIC: {url}")
    http_download_to_file(url, nc_path, expected_min_bytes=10_000)

    n_bytes = nc_path.stat().st_size
    print(f"[L55] downloaded {n_bytes:,} bytes ({n_bytes / 1e6:.1f} MB)")

    ds = xr.open_dataset(str(nc_path))
    da = ds["spei"] if "spei" in ds else list(ds.data_vars)[0]

    # Area-weighted global land mean
    lat = da["lat"] if "lat" in da.coords else da["latitude"]
    weights = np.cos(np.deg2rad(lat.values))
    weights = weights / weights.sum()
    global_mean = da.weighted(xr.DataArray(weights, dims=lat.dims)).mean(
        dim=["lat", "lon"] if "lat" in da.dims else ["latitude", "longitude"]
    )

    dates = pd.to_datetime(global_mean["time"].values)
    values = global_mean.values

    df = pd.DataFrame({"date": dates, f"spei_{spei_scale:02d}": values})
    df = df.sort_values("date").reset_index(drop=True)

    out_path = raw_dir / f"spei{spei_scale:02d}_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L55] saved {out_path}  ({len(df):,} rows, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=url,
        out_path=out_path,
        n_bytes=n_bytes,
        notes=f"SPEIbase v2.11, SPEI-{spei_scale} month timescale. "
              f"Area-weighted global land mean at 0.5deg. 1901-2024.",
    )
    return out_path


if __name__ == "__main__":
    scale = DEFAULT_SCALE
    for arg in sys.argv[1:]:
        if arg.startswith("--spei_scale="):
            scale = int(arg.split("=")[1])
    main(spei_scale=scale)