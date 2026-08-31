# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P41 — Process OSI SAF sea ice concentration NetCDF into monthly extent time series.

Input:  data/raw/osi_saf/ice_conc_{nh|sh}_*.nc (NetCDF daily grids)
Output: data/processed/osi_saf_monthly.parquet

Schema:
    date              : datetime64[ns, UTC]  (month start)
    hemisphere        : str  ("NH" | "SH")
    ice_extent_km2    : float  (total ice extent in km^2, >15% concentration)
    ice_area_km2      : float  (total ice area in km^2, concentration-weighted)
    n_days            : int  (number of days in this month with valid data)
    source_id, extracted_at, processed_at  (provenance stamps)

Method:
    - Reads daily NetCDF grids via xarray
    - Computes ice extent (area of cells with conc > 15%) and ice area (conc * cell_area)
    - Aggregates NH+SH into separate monthly series
    - Uses the polar stereographic grid with known cell areas
"""

from __future__ import annotations
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "OSI_SAF_SEAICE"
SERIES_ID = "osi_saf_monthly"

# OSI SAF polar stereographic grid (NH and SH use same grid spacing)
# Grid: 1120x1120, 10 km resolution on polar stereographic projection
# Cell area varies with latitude but at 10km nominal res, each cell ~100 km^2
# For accurate extent, we multiply by the nominal cell area in km^2
# More precise grid area arrays are available in the NetCDF "gridarea" variable
# but for a robust first pass, we compute bin counts * nominal cell area.
NOMINAL_CELL_AREA_KM2 = 10.0 * 10.0  # 100 km^2 per cell


def _find_raw_files(raw_dir: Path) -> list[Path]:
    """Return list of NH and SH NetCDF files sorted by path."""
    files = sorted(raw_dir.glob("ice_conc_*_*.nc"))
    if not files:
        raise FileNotFoundError(f"No OSI SAF NetCDF files in {raw_dir}; run L41 first.")
    return files


def _extract_extent(filepath: Path) -> pd.DataFrame:
    """Extract sea ice extent and area from one daily NetCDF file.

    Returns DataFrame with columns: date, hemisphere, ice_extent_km2, ice_area_km2
    """
    ds = xr.open_dataset(filepath, decode_times=True)

    # Determine hemisphere from filename
    fname = filepath.name.lower()
    hemisphere = "NH" if "_nh_" in fname else "SH" if "_sh_" in fname else "UK"

    # Identify the ice concentration variable
    # OSI SAF uses 'ice_conc' or 'ice_conc_cdr' (climate data record)
    conc_var = None
    for candidate in ["ice_conc", "ice_conc_cdr", "sea_ice_concentration"]:
        if candidate in ds.data_vars:
            conc_var = candidate
            break
    if conc_var is None:
        # Fallback: find any variable with "conc" in name
        for v in ds.data_vars:
            if "conc" in v.lower():
                conc_var = v
                break
    if conc_var is None:
        raise ValueError(f"No ice concentration variable found in {filepath.name}. "
                         f"Variables: {list(ds.data_vars.keys())}")

    ice_conc = ds[conc_var].values  # fraction 0-1 or percent 0-100

    # Normalize: detect if values are in percent (>1 means percent)
    max_val = float(np.nanmax(ice_conc))
    if max_val > 1.5:
        ice_conc = ice_conc / 100.0

    # Mask NaN and fill gaps
    valid_mask = ~np.isnan(ice_conc)

    # Ice extent: grid cells with >15% concentration, counted by area
    extent_mask = valid_mask & (ice_conc > 0.15)
    extent_cells = np.sum(extent_mask)
    ice_extent_km2 = float(extent_cells * NOMINAL_CELL_AREA_KM2)

    # Ice area: concentration-weighted sum of cell areas
    ice_area_km2 = float(np.nansum(ice_conc * NOMINAL_CELL_AREA_KM2))

    # Extract date from the NetCDF time coordinate
    if "time" in ds.coords:
        t = pd.to_datetime(ds["time"].values)
        if hasattr(t, "item"):
            t_val = t.item() if hasattr(t, "item") else t
        else:
            t_val = t
        date_val = pd.to_datetime(t_val).tz_localize("UTC")
    else:
        # Fallback: parse date from filename
        date_match = re.search(r"(\d{8})", filepath.name)
        if date_match:
            date_val = pd.to_datetime(date_match.group(1), utc=True)
        else:
            date_val = pd.Timestamp.utcnow()

    ds.close()

    return pd.DataFrame([{
        "date": date_val,
        "hemisphere": hemisphere,
        "ice_extent_km2": ice_extent_km2,
        "ice_area_km2": ice_area_km2,
        "n_days": 1,
    }])


def main() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "osi_saf"
    files = _find_raw_files(raw_dir)
    print(f"[P41] found {len(files)} raw NetCDF file(s) in {raw_dir}")

    frames = []
    for fp in files:
        print(f"[P41] processing {fp.name} ...")
        try:
            df_day = _extract_extent(fp)
            frames.append(df_day)
        except Exception as e:
            print(f"[P41] WARNING: could not process {fp.name}: {e}")

    if not frames:
        raise RuntimeError("No OSI SAF files could be processed successfully.")

    df_raw = pd.concat(frames, ignore_index=True)
    df_raw = df_raw.sort_values(["hemisphere", "date"]).reset_index(drop=True)

    # Aggregate to monthly means (one row per hemisphere-month)
    df_raw["year"] = df_raw["date"].dt.year
    df_raw["month"] = df_raw["date"].dt.month

    monthly = df_raw.groupby(["hemisphere", "year", "month"], dropna=False).agg(
        ice_extent_km2=("ice_extent_km2", "mean"),
        ice_area_km2=("ice_area_km2", "mean"),
        n_days=("n_days", "sum"),
    ).reset_index()

    # Reconstruct month-start date
    monthly["date"] = pd.to_datetime(
        monthly["year"].astype(str) + "-" + monthly["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    monthly = monthly.sort_values(["hemisphere", "date"]).reset_index(drop=True)

    print(f"[P41] aggregated to {len(monthly)} hemisphere-month rows")

    df = attach_provenance_columns(monthly, source_ids=[SOURCE_ID])
    df = df[["date", "hemisphere", "ice_extent_km2", "ice_area_km2", "n_days",
             "source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P41] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=files,
        out_path=out_path,
        n_rows=len(df),
        notes=(
            "OSI SAF OSI-450-a monthly NH+SH sea ice extent/area. "
            "Extent = grid cells with >15% conc; Area = conc-weighted sum. "
            f"Grid: {NOMINAL_CELL_AREA_KM2:.0f} km^2 nominal cell area. "
            "Full archive (1979-present) available at Thredds OPeNDAP."
        ),
    )
    return out_path


if __name__ == "__main__":
    main()