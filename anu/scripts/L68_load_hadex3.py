# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L68 -- Load HadEX3 global gridded climate extremes indices (per-index NetCDF).

Source: Met Office Hadley Centre HadEX3, D094
URL:   https://www.metoffice.gov.uk/hadobs/hadex3/download.html

ETCCDI indices (TXx, TNn, Rx5day, CDD, CSDI, etc.)
Gridded at 1.875 x 1.25 deg, covering 1901-2018.
Static release v3.0.4 (Jan 2022).

CHANGE 2026-07: The combined monthly NetCDF (HadEX3_3.0.4_1901-2018_monthly.nc) is GONE.
Each index is now a separate .nc.gz file at:
  https://www.metoffice.gov.uk/hadobs/hadex3/aux_data/HadEX3_{INDEX}_1901-2018_ADW_61-90_1.25x1.875deg_numdls.nc.gz

Loader downloads per-index files and computes global means, saving as parquet.
Remove per-index NetCDFs unless --full.
"""

from __future__ import annotations
import datetime as dt
import gzip
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import xarray as xr
from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "HADEX3"

HADEX3_AUX_BASE = "https://www.metoffice.gov.uk/hadobs/hadex3/aux_data"

# Core ETCCDI indices (temperature + precipitation extremes)
HADEX3_INDICES = [
    "TXx", "TXn", "TNx", "TNn",  # temperature extremes
    "TX90p", "TX10p", "TN90p", "TN10p",  # percentile-based
    "FD", "ID", "SU", "TR",  # threshold days
    "WSDI", "CSDI",  # spell duration
    "DTR",  # diurnal temp range
    "Rx1day", "Rx5day",  # precipitation extremes
    "SDII", "R10mm", "R20mm",  # precip intensity
    "CDD", "CWD",  # dry/wet spells
    "PRCPTOT",  # total precip
]


def _index_url(index: str) -> str:
    """Construct per-index download URL."""
    return f"{HADEX3_AUX_BASE}/HadEX3_{index}_1901-2018_ADW_61-90_1.25x1.875deg_numdls.nc.gz"


def main(full: bool = False) -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "hadex3"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Download per-index .nc.gz files, decompress, compute global mean
    total_bytes = 0
    for index in HADEX3_INDICES:
        nc_path = raw_dir / f"HadEX3_{index}_1901-2018_ADW_61-90_1.25x1.875deg_numdls.nc"
        if nc_path.exists():
            print(f"[L68] {index}: already downloaded, skipping")
            total_bytes += nc_path.stat().st_size
            continue

        url = _index_url(index)
        gz_path = raw_dir / f"{nc_path.name}.gz"
        try:
            print(f"[L68] downloading {index} (~12 MB gzipped)...")
            http_download_to_file(url, gz_path, timeout=300, expected_min_bytes=1_000_000)
            # Decompress
            with gzip.open(gz_path, "rb") as f_in:
                with open(nc_path, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
            gz_path.unlink()  # remove gz after decompression
            total_bytes += nc_path.stat().st_size
            print(f"[L68]   {index}: {nc_path.stat().st_size:,} bytes")
        except Exception as e:
            print(f"[L68] WARNING: {index} download failed: {e}")

    if total_bytes == 0:
        raise RuntimeError("All HadEX3 index downloads failed.")

    print("[L68] opening per-index NetCDFs with xarray, computing global means ...")

    # Process each index separately (one NetCDF per index)
    records = []
    for index in HADEX3_INDICES:
        nc_path = raw_dir / f"HadEX3_{index}_1901-2018_ADW_61-90_1.25x1.875deg_numdls.nc"
        if not nc_path.exists():
            continue
        try:
            ds = xr.open_dataset(str(nc_path))
            # HadEX3 per-index files typically have the index name as a variable
            # plus 'num' (station count) and 'numdls' (station count after DLS check)
            var_name = index
            if var_name not in ds:
                # Try lowercased or other conventions
                var_name = list(ds.data_vars)[0]
            da = ds[var_name]
            lat = ds["latitude"] if "latitude" in ds.coords else ds["lat"]
            weights = np.cos(np.deg2rad(lat.values))
            weights = weights / weights.sum()
            global_mean = da.weighted(
                xr.DataArray(weights, dims=[lat.name])
            ).mean(dim=["latitude", "longitude"] if "latitude" in da.dims
                    else ["lat", "lon"])
            values = global_mean.values
            dates = pd.to_datetime(global_mean["time"].values)
            for t, v in zip(dates, values):
                records.append({
                    "date": t,
                    "index": index,
                    "global_mean_value": v,
                })
            ds.close()
        except Exception as e:
            print(f"[L68] WARNING: could not compute global mean for {index}: {e}")

    df = pd.DataFrame(records)
    if df.empty:
        raise RuntimeError("No index global means computed; check variable names")

    out_path = raw_dir / "hadex3_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    n_indices = df["index"].nunique()
    print(f"[L68] saved {out_path}  ({len(df):,} rows, {n_indices} indices, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    if not full:
        print("[L68] removing per-index NetCDFs (use --full to keep)")
        for index in HADEX3_INDICES:
            nc_path = raw_dir / f"HadEX3_{index}_1901-2018_ADW_61-90_1.25x1.875deg_numdls.nc"
            if nc_path.exists():
                nc_path.unlink()

    stamp_extraction(
        source_id=SOURCE_ID,
        url="https://www.metoffice.gov.uk/hadobs/hadex3/download.html",
        out_path=out_path,
        n_bytes=total_bytes,
        notes=f"HadEX3 v3.0.4. Area-weighted global means for {n_indices} extreme indices "
              f"from per-index .nc.gz files. Native: 1.875x1.25 deg, 1901-2018. "
              f"Per-index NetCDFs {'kept' if full else 'removed'}.",
    )
    return out_path


if __name__ == "__main__":
    full_flag = "--full" in sys.argv
    main(full=full_flag)