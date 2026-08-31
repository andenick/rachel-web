# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P32 — Process ERSST v5 monthly gridded SST into a tidy global-mean monthly parquet.

Input:  data/raw/ersst_v5/ersst.v5.<date>.nc
Output: data/processed/ersst_v5_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    sst_c                : float (global mean SST, deg C)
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


SOURCE_ID = "ERSST_V5"
SERIES_ID = "ersst_v5_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ersst_v5"
    candidates = sorted(raw_dir.glob("ersst.v5.*.nc"))
    if not candidates:
        raise FileNotFoundError(f"No ERSST v5 NetCDF in {raw_dir}; run L32 first.")
    return candidates[-1]


def _compute_global_mean_sst(ds: xr.Dataset) -> pd.DataFrame:
    """Area-weighted global mean SST from ERSST v5 2-degree gridded NetCDF."""
    # ERSST v5 variable: 'sst' (lat, lon, time)
    sst = ds["sst"]

    if hasattr(sst, "values") and isinstance(sst.values, (np.ma.MaskedArray,)):
        sst = sst.where(sst != sst.attrs.get("_FillValue", -1e30), np.nan)

    # Detect coordinate names (ERSST uses 'lat'/'lon')
    lat_name = "lat" if "lat" in ds.coords else "latitude"
    lon_name = "lon" if "lon" in ds.coords else "longitude"

    lat = ds[lat_name].values
    weights = np.cos(np.deg2rad(lat))
    weights = np.where(np.isnan(weights), 0, weights)
    weights = weights / weights.sum()

    weights_da = xr.DataArray(weights, dims=[lat_name], coords={lat_name: lat})
    # Include 'lev' dimension if present (ERSST v5 has lev=1)
    avg_dims = [lat_name, lon_name]
    if "lev" in sst.dims:
        avg_dims.append("lev")
    global_mean = sst.weighted(weights_da).mean(dim=avg_dims)

    vals = global_mean.values
    if isinstance(vals, np.ma.MaskedArray):
        vals = vals.filled(np.nan)

    # Handle cftime dates
    time_raw = ds["time"].values
    try:
        time_vals = pd.to_datetime(time_raw)
    except (TypeError, ValueError):
        # cftime objects or mixed formats — convert manually
        converted = []
        for t in time_raw:
            if hasattr(t, 'year'):
                converted.append(pd.Timestamp(
                    year=t.year, month=t.month, day=t.day,
                    hour=getattr(t, 'hour', 0),
                    minute=getattr(t, 'minute', 0),
                    second=getattr(t, 'second', 0),
                    tz='UTC'))
            else:
                converted.append(pd.Timestamp(str(t), tz='UTC'))
        time_vals = pd.DatetimeIndex(converted)
    if hasattr(time_vals, "tz") and time_vals.tz is None:
        time_vals = time_vals.tz_localize("UTC")

    df = pd.DataFrame({
        "date": time_vals,
        "sst_c": vals.astype(float),
    })
    df["date"] = df["date"].dt.to_period("M").dt.to_timestamp()
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df = df.dropna(subset=["sst_c"]).sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "sst_c"]]


def _parse_ersst(path: Path) -> pd.DataFrame:
    ds = xr.open_dataset(path, decode_times=True, use_cftime=True)
    try:
        return _compute_global_mean_sst(ds)
    finally:
        ds.close()


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P32] reading {raw_path.name}")
    df = _parse_ersst(raw_path)
    print(f"[P32] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P32] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Area-weighted global mean SST from 2-degree gridded ERSST v5; deg C",
    )
    return out_path


if __name__ == "__main__":
    main()