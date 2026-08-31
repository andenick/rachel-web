# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P37 — Process EN.4.2.2 subsurface temperature analysis into surface temp monthly parquet.

Input:  data/raw/en4/EN.4.2.2.analyses.g10.<date>.nc
Output: data/processed/en4_surface_temp_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    temp_c               : float (global mean surface temperature, deg C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "EN4"
SERIES_ID = "en4_surface_temp_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "en4"
    candidates = sorted(raw_dir.glob("EN.4.2.2.analyses.g10.*.nc"))
    if not candidates:
        raise FileNotFoundError(f"No EN4 NetCDF in {raw_dir}; run L37 first.")
    return candidates[-1]


def _parse_en4_surface_temp(path: Path) -> pd.DataFrame:
    """EN4 monthly analysis: temperature(lat, lon, depth, time) or similar."""
    ds = xr.open_dataset(path, decode_times=True, use_cftime=True)
    try:
        # Find temperature variable
        temp_var = None
        for v in ["temperature", "temp", "pot_temp", "thetao", "Temperature"]:
            if v in ds.data_vars:
                temp_var = v
                break
        if temp_var is None:
            raise KeyError(f"Could not identify temperature variable. Available: {list(ds.data_vars)}")

        temp = ds[temp_var]

        # Extract surface level (first depth index)
        depth_dim = None
        for d in ["depth", "Depth", "z", "lev", "level"]:
            if d in temp.dims:
                depth_dim = d
                break

        if depth_dim is not None:
            temp_surface = temp.isel({depth_dim: 0})
        else:
            temp_surface = temp

        # Area-weighted global mean
        lat_dim = None
        for d in ["lat", "latitude", "Latitude"]:
            if d in temp_surface.dims:
                lat_dim = d
                break
        lon_dim = None
        for d in ["lon", "longitude", "Longitude"]:
            if d in temp_surface.dims:
                lon_dim = d
                break

        if lat_dim and lon_dim:
            lat = ds[lat_dim].values
            weights = np.cos(np.deg2rad(lat))
            weights = np.where(np.isnan(weights), 0, weights)
            weights = weights / weights.sum()
            global_mean = temp_surface.weighted(weights).mean(dim=[lat_dim, lon_dim])
        else:
            global_mean = temp_surface.mean()

        vals = global_mean.values
        if isinstance(vals, np.ma.MaskedArray):
            vals = vals.filled(np.nan)

        if "time" in ds.coords:
            time_vals = pd.to_datetime(ds["time"].values)
        else:
            time_vals = [pd.Timestamp.now(tz="UTC")]

        if not isinstance(time_vals, pd.DatetimeIndex):
            time_vals = pd.to_datetime(time_vals)
        if time_vals.tz is None:
            time_vals = time_vals.tz_localize("UTC")

        vals_flat = np.atleast_1d(vals)
        time_flat = time_vals[:len(vals_flat)] if len(time_vals) >= len(vals_flat) else time_vals

        df = pd.DataFrame({
            "date": time_flat,
            "temp_c": vals_flat.astype(float),
        })
        df["date"] = df["date"].dt.to_period("M").dt.to_timestamp()
        df["year"] = df["date"].dt.year
        df["month"] = df["date"].dt.month
        df = df.dropna(subset=["temp_c"]).sort_values("date").reset_index(drop=True)
        return df[["date", "year", "month", "temp_c"]]
    finally:
        ds.close()


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P37] reading {raw_path.name}")
    df = _parse_en4_surface_temp(raw_path)
    print(f"[P37] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P37] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Global mean surface (level 0) ocean temperature from EN4.2.2 monthly analysis (Gouretski+Cheng 2020 bias correction); deg C",
    )
    return out_path


if __name__ == "__main__":
    main()