# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P94 -- Process HadUK-Grid UK gridded climate data into tidy parquet.

Input:  data/raw/haduk_grid/haduk_grid_<date>.nc
Output: data/processed/haduk_grid_uk_mean.parquet

UK Met Office HadUK-Grid: 1km gridded monthly climate data for the UK.
NetCDF file extracted to spatial-mean monthly time series.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "HADUK_GRID"
SERIES_ID = "haduk_grid_uk_mean"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "haduk_grid"
    candidates = sorted(raw_dir.glob("haduk_grid_*.nc"))
    if not candidates:
        raise FileNotFoundError(f"No HadUK-Grid raw file in {raw_dir}; run L94 first.")
    return candidates[-1]


def _parse_haduk(path: Path) -> pd.DataFrame:
    """HadUK-Grid NetCDF: extract spatial mean across UK grid for each time step.

    Uses xarray if available; falls back to netCDF4 manual extraction.
    """
    try:
        import xarray as xr

        ds = xr.open_dataset(path)
        print(f"[P94] opened NetCDF: {dict(ds.dims)}, variables: {list(ds.data_vars.keys())}")

        # Find the primary data variable (typically tas, tasmax, tasmin, or rainfall)
        primary_var = next(
            (v for v in ds.data_vars if any(k in v.lower() for k in ["tas", "temp", "rain", "precip"])),
            list(ds.data_vars.keys())[0] if ds.data_vars else None,
        )
        if primary_var is None:
            raise RuntimeError("No data variables found in HadUK-Grid NetCDF")

        da = ds[primary_var]
        # Compute spatial mean (latitude/longitude dimensions)
        spatial_dims = [d for d in da.dims if d not in ("time",)]
        if spatial_dims:
            da_mean = da.mean(dim=spatial_dims)
        else:
            da_mean = da

        df = da_mean.to_dataframe().reset_index()
        if "time" in df.columns:
            df["time"] = pd.to_datetime(df["time"])
        return df

    except ImportError:
        print("[P94] xarray not available, falling back to netCDF4")
        import netCDF4

        nc = netCDF4.Dataset(path, "r")
        print(f"[P94] netCDF dimensions: {list(nc.dimensions.keys())}")
        print(f"[P94] netCDF variables: {list(nc.variables.keys())}")

        # Simple fallback: extract first data variable
        for vname in ["tas", "tasmax", "tasmin", "rainfall", "precip"]:
            if vname in nc.variables:
                var = nc.variables[vname]
                data = var[:]
                time_var = nc.variables.get("time")
                if time_var:
                    import datetime as dt

                    units = getattr(time_var, "units", "days since 1850-01-01")
                    base_str = units.split("since")[-1].strip()
                    base_date = dt.datetime.strptime(base_str, "%Y-%m-%d")
                    times = [base_date + dt.timedelta(days=float(t)) for t in time_var[:]]
                else:
                    times = list(range(len(data)))

                # Compute spatial mean
                if data.ndim > 1:
                    axis = tuple(range(1, data.ndim))
                    mean_vals = data.mean(axis=axis)
                else:
                    mean_vals = data

                df = pd.DataFrame({"time": times, vname: mean_vals})
                nc.close()
                return df

        nc.close()
        raise RuntimeError("No recognizable data variable in HadUK-Grid NetCDF")


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P94] reading {raw_path.name}  ({raw_path.stat().st_size:,} bytes)")
    df = _parse_haduk(raw_path)
    print(f"[P94] parsed {len(df):,} rows, columns: {list(df.columns)}")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P94] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="HadUK-Grid UK monthly gridded climate (spatial mean), 1km resolution",
    )
    return out_path


if __name__ == "__main__":
    main()