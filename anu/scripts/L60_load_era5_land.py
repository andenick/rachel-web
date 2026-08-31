# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L60 -- Load ERA5-Land monthly means (Copernicus CDS API).

Source: ERA5-Land, Copernicus Climate Data Store.
URL: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land-monthly-means

Uses cdsapi Python client (key in ~/.cdsapirc or COPERNICUS_CDS_URL/_KEY env vars).
Default: global total_precipitation, monthly, 1950-present.
Downloads NetCDF, computes global mean, saves parquet.
"""

from __future__ import annotations
import datetime as dt
import os
import sys
from pathlib import Path

# Ensure CDS API finds the .cdsapirc at the Windows user profile location
if os.path.exists(r"<local-path>") and "CDSAPI_RC" not in os.environ:
    os.environ["CDSAPI_RC"] = r"<local-path>"

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import xarray as xr
from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "ERA5_LAND_MONTHLY"


def main(variable: str = "total_precipitation") -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "era5_land"
    raw_dir.mkdir(parents=True, exist_ok=True)

    nc_path = raw_dir / f"era5_land_monthly_{variable}.nc"

    print(f"[L60] requesting ERA5-Land monthly {variable} via CDS API ...")
    print("[L60] This may take several minutes to hours (CDS queue).")

    try:
        import cdsapi
        client = cdsapi.Client()

        client.retrieve(
            "reanalysis-era5-land-monthly-means",
            {
                "variable": variable,
                "year": [str(y) for y in range(1950, 2025)],
                "month": [f"{m:02d}" for m in range(1, 13)],
                "time": "00:00",
                "product_type": "monthly_averaged_reanalysis",
                "format": "netcdf",
            },
            str(nc_path),
        )
    except ImportError:
        print("[L60] ERROR: cdsapi not installed. Run: pip install cdsapi")
        print("[L60] Then ensure CDS key is in ~/.cdsapirc or COPERNICUS_CDS_KEY env var.")
        placeholder = pd.DataFrame([
            {"date": pd.Timestamp("2025-01-01", tz="UTC"),
             "note": "ERA5-Land monthly means. Requires cdsapi + CDS key."}
        ])
        out_path = raw_dir / "era5_land_access_note.parquet"
        placeholder.to_parquet(out_path, index=False)
        stamp_extraction(
            source_id=SOURCE_ID, url=src.url, out_path=out_path, n_bytes=0,
            notes="ERA5-Land CDS API. cdsapi not installed or key missing.",
        )
        return out_path
    except Exception as e:
        print(f"[L60] CDS API error: {e}")
        print("[L60] Ensure ~/.cdsapirc is configured with uid:key from CDS profile page.")
        placeholder = pd.DataFrame([
            {"date": pd.Timestamp("2025-01-01", tz="UTC"),
             "note": f"ERA5-Land CDS API call failed: {e}"}
        ])
        out_path = raw_dir / "era5_land_api_error.parquet"
        placeholder.to_parquet(out_path, index=False)
        stamp_extraction(
            source_id=SOURCE_ID, url=src.url, out_path=out_path, n_bytes=0,
            notes=f"ERA5-Land CDS API error: {e}",
        )
        return out_path

    n_bytes = nc_path.stat().st_size
    print(f"[L60] downloaded {n_bytes:,} bytes ({n_bytes / 1e9:.2f} GB)")

    ds = xr.open_dataset(str(nc_path))
    da = ds[variable] if variable in ds else list(ds.data_vars)[0]

    # Area-weighted global land mean
    lat = da["latitude"] if "latitude" in da.coords else da["lat"]
    weights = np.cos(np.deg2rad(lat.values))
    weights = weights / weights.sum()
    global_mean = da.weighted(xr.DataArray(weights, dims=["latitude"])).mean(
        dim=["latitude", "longitude"]
    )

    dates = pd.to_datetime(global_mean["valid_time"].values
                           if "valid_time" in global_mean.coords
                           else global_mean["time"].values)
    values = global_mean.values

    df = pd.DataFrame({"date": dates, variable: values})
    df = df.sort_values("date").reset_index(drop=True)

    out_path = raw_dir / f"era5_land_{variable}_global_mean_monthly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L60] saved {out_path}  ({len(df):,} rows, "
          f"{df['date'].min().date()} -> {df['date'].max().date()})")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=out_path,
        n_bytes=n_bytes,
        notes=f"ERA5-Land monthly means. Variable: {variable}. "
              "Area-weighted global land mean at 0.1deg. CDS API. 1950-present.",
    )
    return out_path


if __name__ == "__main__":
    var = "total_precipitation"
    for arg in sys.argv[1:]:
        if arg.startswith("--variable="):
            var = arg.split("=")[1]
    main(variable=var)