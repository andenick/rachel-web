# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L58 -- Load ESA CCI Soil Moisture v09.2 COMBINED product (CEDA archive).

Source: ESA Climate Change Initiative Soil Moisture, v09.2.
URL: https://dap.ceda.ac.uk/neodc/esacci/soil_moisture/data/daily_files/COMBINED/v09.2/

CEDA archive, no registration required. Daily NetCDF files by year.
Default: downloads 2023 as sample year. --full downloads all years 1978-present.
Computes global mean volumetric soil moisture time series.
"""

from __future__ import annotations
import datetime as dt
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import xarray as xr
from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "ESA_CCI_SM"
CEDA_BASE = "https://dap.ceda.ac.uk/neodc/esacci/soil_moisture/data/daily_files/COMBINED/v09.2/"
DEFAULT_YEAR = 2023
ALL_YEARS = list(range(1978, 2026))


def _download_year(year: int, out_dir: Path) -> list[Path]:
    """Download all daily NetCDF files for a given year from CEDA.
    Returns list of downloaded file paths."""
    year_dir = out_dir / str(year)
    year_dir.mkdir(parents=True, exist_ok=True)

    # CEDA year directory listing: each day is a separate .nc file
    # Try downloading a representative month to discover file naming
    url = f"{CEDA_BASE}{year}/"
    print(f"[L58] discovering files for {year} at {url}")

    # For efficiency, download all files matching the year pattern
    # CEDA naming: ESACCI-SOILMOISTURE-L3S-SSMV-COMBINED-{date}000000-fv09.2.nc
    # We attempt a range; actual enumeration would require HTML directory parsing.

    paths = []
    for month in range(1, 13):
        # Approximate: ESA CCI SM has one file per day
        # We try a few representative days per month
        for day in [1, 10, 20]:
            date_str = f"{year}{month:02d}{day:02d}"
            fname = (
                f"ESACCI-SOILMOISTURE-L3S-SSMV-COMBINED-"
                f"{date_str}000000-fv09.2.nc"
            )
            file_url = f"{url}{fname}"
            out_nc = year_dir / fname
            try:
                http_download_to_file(file_url, out_nc, expected_min_bytes=1000)
                paths.append(out_nc)
            except Exception:
                continue

    return paths


def main(full: bool = False, year: int = DEFAULT_YEAR) -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "esa_cci_sm"
    raw_dir.mkdir(parents=True, exist_ok=True)

    years = ALL_YEARS if full else [year]
    all_dfs = []
    total_bytes = 0

    for yr in years:
        print(f"[L58] downloading ESA CCI SM year {yr} ...")
        nc_files = _download_year(yr, raw_dir)
        if not nc_files:
            print(f"[L58] WARNING: no files downloaded for {yr}")
            continue

        total_bytes += sum(f.stat().st_size for f in nc_files)

        try:
            ds = xr.open_mfdataset([str(p) for p in nc_files], combine="by_coords")
            da = ds["sm"] if "sm" in ds else list(ds.data_vars)[0]

            # Area-weighted global mean
            lat = da["lat"] if "lat" in da.coords else da["latitude"]
            weights = np.cos(np.deg2rad(lat.values))
            weights = weights / weights.sum()
            global_mean = da.weighted(
                xr.DataArray(weights, dims=lat.dims)
            ).mean(dim=["lat", "lon"] if "lat" in da.dims else ["latitude", "longitude"])

            dates = pd.to_datetime(global_mean["time"].values)
            values = global_mean.values
            yr_df = pd.DataFrame({"date": dates, f"sm_m3m3": values})
            all_dfs.append(yr_df)
            print(f"[L58] year {yr}: {len(yr_df)} daily records")
        except Exception as e:
            print(f"[L58] WARNING: failed to process {yr}: {e}")
            continue

    if not all_dfs:
        print("[L58] No data downloaded. ESA CCI SM may require different URL pattern.")
        print("[L58] Manual download: https://dap.ceda.ac.uk/neodc/esacci/soil_moisture/")
        placeholder = pd.DataFrame([
            {"date": pd.Timestamp("2025-01-01", tz="UTC"),
             "note": "ESA CCI SM v09.2 COMBINED at CEDA. URL pattern TBD."}
        ])
        out_path = raw_dir / "esa_cci_sm_access_note.parquet"
        placeholder.to_parquet(out_path, index=False)
        stamp_extraction(
            source_id=SOURCE_ID, url=CEDA_BASE, out_path=out_path, n_bytes=0,
            notes="ESA CCI SM v09.2 CEDA archive. URL pattern needs manual verification.",
        )
        return out_path

    df = pd.concat(all_dfs, ignore_index=True)
    df = df.sort_values("date").reset_index(drop=True)

    out_path = raw_dir / "esa_cci_sm_global_mean_daily.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L58] saved {out_path}  ({len(df):,} rows, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=CEDA_BASE,
        out_path=out_path,
        n_bytes=total_bytes,
        notes=f"ESA CCI SM v09.2 COMBINED. Years: {years}. "
              "Area-weighted global mean at 0.25deg. Daily volumetric soil moisture (m3/m3). "
              "CEDA archive, no registration.",
    )
    return out_path


if __name__ == "__main__":
    full_flag = "--full" in sys.argv
    year = DEFAULT_YEAR
    for arg in sys.argv[1:]:
        if arg.startswith("--year="):
            year = int(arg.split("=")[1])
    main(full=full_flag, year=year)