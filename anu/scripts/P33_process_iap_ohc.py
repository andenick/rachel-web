# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P33 — Process IAP OHC v4.2 monthly NetCDF files into global-mean OHC monthly parquet.

Input:  data/raw/iap_ohc/IAP_OHC_2000_2009_<date>/  (extracted monthly NC files)
Output: data/processed/iap_ohc_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    ohc_zj               : float (global ocean heat content 0-2000m, ZJ)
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


SOURCE_ID = "IAP_OHC"
SERIES_ID = "iap_ohc_monthly"


def _find_latest_extract_dir() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "iap_ohc"
    # Filter: only directories (skip .zip files which share the naming pattern)
    candidates = sorted([p for p in raw_dir.glob("IAP_OHC_2000_2009_*") if p.is_dir()])
    if not candidates:
        raise FileNotFoundError(f"No extracted IAP OHC directory in {raw_dir}; run L33 first.")
    return candidates[-1]


def _parse_iap_monthly(extract_dir: Path) -> pd.DataFrame:
    """Parse all monthly OHC NetCDF files in the extracted directory."""
    nc_files = sorted(extract_dir.glob("*.nc"))
    if not nc_files:
        raise FileNotFoundError(f"No NC files found in {extract_dir}")

    print(f"[P33] found {len(nc_files)} monthly NC files")
    rows = []
    for nc_path in nc_files:
        try:
            ds = xr.open_dataset(nc_path, decode_times=True)
            # IAP OHC NC files typically have a 2D/3D OHC field
            # Find the OHC variable (might be 'ohc', 'heat_content', etc.)
            ohc_var = None
            for v in ["ohc", "heat_content", "OHC", "ocean_heat_content"]:
                if v in ds.data_vars:
                    ohc_var = v
                    break
            if ohc_var is None and len(ds.data_vars) > 0:
                # Use the first data variable that has lat/lon dimensions
                for v, da in ds.data_vars.items():
                    if da.ndim >= 2:
                        ohc_var = v
                        break
            if ohc_var is None:
                ds.close()
                continue

            ohc = ds[ohc_var]
            global_sum = float(ohc.sum().values)
            # Try to get time from filename or data
            time_val = None
            if "time" in ds.coords:
                time_val = pd.to_datetime(ds["time"].values)
                if hasattr(time_val, "values") or hasattr(time_val, "__len__"):
                    if hasattr(time_val, "__iter__") and not isinstance(time_val, str):
                        time_val = time_val.ravel()[0] if hasattr(time_val, "ravel") else time_val
                time_val = pd.Timestamp(time_val)
            else:
                # Extract year/month from filename pattern
                stem = nc_path.stem
                for part in stem.split("_"):
                    if len(part) == 6 and part.isdigit():
                        time_val = pd.Timestamp(f"{part[:4]}-{part[4:]}-01", tz="UTC")
                        break
                if time_val is None:
                    ds.close()
                    continue

            rows.append({
                "date": pd.Timestamp(time_val).to_period("M").to_timestamp(),
                "ohc_raw": global_sum,
            })
            ds.close()
        except Exception as exc:
            print(f"[P33] skip {nc_path.name}: {exc}")
            continue

    if not rows:
        raise RuntimeError(f"No valid IAP OHC data extracted from {len(nc_files)} files")

    df = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    # Convert to ZJ (10^21 J) — netCDF OHC often in Joules, global sum ~1e21-1e23
    median_val = df["ohc_raw"].median()
    if median_val > 1e25:
        df["ohc_zj"] = df["ohc_raw"] / 1e21
    elif median_val < 1e18:
        df["ohc_zj"] = df["ohc_raw"] * 1e3
    else:
        df["ohc_zj"] = df["ohc_raw"] / 1e21

    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df = df.dropna(subset=["ohc_zj"])
    return df[["date", "year", "month", "ohc_zj"]]


def main() -> Path:
    extract_dir = _find_latest_extract_dir()
    print(f"[P33] reading from {extract_dir.name}")
    df = _parse_iap_monthly(extract_dir)
    print(f"[P33] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P33] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[extract_dir],
        out_path=out_path,
        n_rows=len(df),
        notes="Global sum OHC 0-2000m from IAP v4.2 monthly gridded NetCDF; converted to ZJ (10^21 J)",
    )
    return out_path


if __name__ == "__main__":
    main()