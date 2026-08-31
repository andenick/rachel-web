# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L59 -- Load PERSIANN-CDR monthly precipitation (NOAA CDR / CHRS UC Irvine).

Source: PERSIANN-CDR v1 r1, NOAA NCEI Climate Data Record.
URL: https://www.ncei.noaa.gov/data/precipitation-persiann/access/

Neural-network-based satellite precipitation. 0.25deg, 60N-60S, 1983-present.
Downloads NetCDF files by year, computes area-weighted global mean, saves parquet.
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


SOURCE_ID = "PERSIANN"
NCEI_BASE = "https://www.ncei.noaa.gov/data/precipitation-persiann/access/"
DEFAULT_YEARS = list(range(1983, 2025))


def _try_download_year(year: int, out_dir: Path) -> Path | None:
    """Download PERSIANN-CDR for one year. Returns path or None."""
    year_dir = out_dir / str(year)
    year_dir.mkdir(parents=True, exist_ok=True)

    # NCEI CDR naming patterns (vary by version)
    candidates = [
        f"PERSIANN-CDR_v01r01_{year}.nc",
        f"persiann_cdr_{year}.nc",
        f"PERSIANN-CDR_v01r01_{year}0101_{year}1231.nc",
    ]

    for fname in candidates:
        url = f"{NCEI_BASE}{fname}"
        out_nc = year_dir / fname
        try:
            http_download_to_file(url, out_nc, expected_min_bytes=10_000)
            return out_nc
        except Exception:
            continue
    return None


def main(full: bool = False, year: int | None = None) -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "persiann"
    raw_dir.mkdir(parents=True, exist_ok=True)

    years = DEFAULT_YEARS if full else ([year] if year else [DEFAULT_YEARS[-1]])
    all_dfs = []
    total_bytes = 0

    for yr in years:
        print(f"[L59] downloading PERSIANN-CDR year {yr} ...")
        nc_path = _try_download_year(yr, raw_dir)
        if nc_path is None:
            print(f"[L59] WARNING: failed to download {yr} (URL pattern may need update)")
            continue

        total_bytes += nc_path.stat().st_size
        try:
            ds = xr.open_dataset(str(nc_path))
            da = ds["precipitation"] if "precipitation" in ds else list(ds.data_vars)[0]

            # Area-weighted mean (60N-60S)
            lat = da["lat"] if "lat" in da.coords else da["latitude"]
            weights = np.cos(np.deg2rad(lat.values))
            weights = weights / weights.sum()
            global_mean = da.weighted(
                xr.DataArray(weights, dims=lat.dims)
            ).mean(dim=["lat", "lon"] if "lat" in da.dims else ["latitude", "longitude"])

            dates = pd.to_datetime(global_mean["time"].values)
            values = global_mean.values
            yr_df = pd.DataFrame({"date": dates, "precip_mm_per_month": values})
            all_dfs.append(yr_df)
            print(f"[L59] year {yr}: {len(yr_df)} records")
        except Exception as e:
            print(f"[L59] WARNING: failed to process {yr}: {e}")

    if not all_dfs:
        print("[L59] No data downloaded. PERSIANN NCEI URL pattern may need update.")
        print("[L59] Alternative: CHRS Data Portal https://chrsdata.eng.uci.edu/")
        placeholder = pd.DataFrame([
            {"date": pd.Timestamp("2025-01-01", tz="UTC"),
             "note": "PERSIANN-CDR at NCEI. URL pattern needs verification."}
        ])
        out_path = raw_dir / "persiann_access_note.parquet"
        placeholder.to_parquet(out_path, index=False)
        stamp_extraction(
            source_id=SOURCE_ID, url=NCEI_BASE, out_path=out_path, n_bytes=0,
            notes="PERSIANN-CDR v1r1 at NCEI. URL pattern needs manual verification. "
                   "Alt: chrsdata.eng.uci.edu.",
        )
        return out_path

    df = pd.concat(all_dfs, ignore_index=True)
    df = df.sort_values("date").reset_index(drop=True)

    out_path = raw_dir / "persiann_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L59] saved {out_path}  ({len(df):,} rows, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=NCEI_BASE,
        out_path=out_path,
        n_bytes=total_bytes,
        notes=f"PERSIANN-CDR v1r1 monthly. Years: {years[0]}-{years[-1]}. "
              "Area-weighted mean (60N-60S) at 0.25deg. NOAA CDR.",
    )
    return out_path


if __name__ == "__main__":
    full_flag = "--full" in sys.argv
    year = None
    for arg in sys.argv[1:]:
        if arg.startswith("--year="):
            year = int(arg.split("=")[1])
    main(full=full_flag, year=year)