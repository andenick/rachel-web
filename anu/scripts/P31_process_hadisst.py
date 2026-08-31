# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P31 — Process HadISST monthly gridded SST into a tidy global-mean monthly parquet.

Input:  data/raw/hadisst/HadISST_sst_<date>.nc
Output: data/processed/hadisst_monthly.parquet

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


SOURCE_ID = "HADISST"
SERIES_ID = "hadisst_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "hadisst"
    candidates = sorted(raw_dir.glob("HadISST_sst_*.nc"))
    if not candidates:
        raise FileNotFoundError(f"No HadISST NetCDF in {raw_dir}; run L31 first.")
    return candidates[-1]


def _compute_global_mean_sst(ds: xr.Dataset) -> pd.DataFrame:
    """Area-weighted global mean SST from HadISST gridded NetCDF."""
    sst = ds["sst"]

    # Replace fill values
    if hasattr(sst, "values") and isinstance(sst.values, np.ma.MaskedArray):
        sst = sst.where(sst != sst.attrs.get("_FillValue", -1e30), np.nan)

    # Area weights: cosine of latitude
    lat = ds["latitude"].values
    weights = np.cos(np.deg2rad(lat))
    weights = np.where(np.isnan(weights), 0, weights)
    weights = weights / weights.sum()

    # Global mean per time step
    # xarray >= 2024: .weighted() requires a DataArray
    weights_da = xr.DataArray(weights, dims=["latitude"], coords={"latitude": lat})
    ndim = sst.ndim
    if ndim == 3:
        # (time, lat, lon)
        global_mean = sst.weighted(weights_da).mean(dim=["latitude", "longitude"])
    elif ndim == 2 and "time" not in sst.dims:
        global_mean = sst.weighted(weights_da).mean(dim=["latitude"])
    else:
        raise ValueError(f"Unexpected SST dimensions: {sst.dims}")

    vals = global_mean.values
    if isinstance(vals, np.ma.MaskedArray):
        vals = vals.filled(np.nan)

    # Handle cftime dates (pre-1800 data in HadISST)
    time_raw = ds["time"].values
    try:
        time_vals = pd.to_datetime(time_raw)
    except (TypeError, ValueError):
        # cftime objects or mixed formats — convert manually
        import cftime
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


def _parse_hadisst(path: Path) -> pd.DataFrame:
    ds = xr.open_dataset(path, decode_times=True, use_cftime=True)
    try:
        return _compute_global_mean_sst(ds)
    finally:
        ds.close()


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P31] reading {raw_path.name}")
    df = _parse_hadisst(raw_path)
    print(f"[P31] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P31] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Area-weighted global mean SST from 1-degree gridded HadISST; deg C",
    )
    return out_path


if __name__ == "__main__":
    main()