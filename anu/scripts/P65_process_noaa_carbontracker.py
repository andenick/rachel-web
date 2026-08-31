# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P65 -- Process NOAA CarbonTracker CT2022 regional flux totals into tidy parquet.

Input:  data/raw/carbontracker/ (NetCDF files from L65)
Output: data/processed/carbontracker_regionflux.parquet

2026-07-04: format changed from ASCII text to NetCDF. Pre-computed global_total_monthly.txt
removed from NOAA FTP. Now uses regionfluxes NetCDF files.
NetCDF processing requires netCDF4 or xarray package.
"""

from __future__ import annotations
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "NOAA_CARBONTRACKER"
SERIES_ID = "carbontracker_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "carbontracker"
    # 2026-07-04: text summaries removed; now using NetCDF files
    # Check for NetCDF files first, then legacy TXT
    nc_candidates = sorted(raw_dir.glob("carbontracker_regionflux_*.nc"))
    if nc_candidates:
        return nc_candidates[-1]
    txt_candidates = sorted(raw_dir.glob("carbontracker_global_total_*.txt"))
    if txt_candidates:
        print("[P65] using legacy TXT format (pre-2026-07-04)")
        return txt_candidates[-1]
    raise FileNotFoundError(
        f"No Carbontracker raw file in {raw_dir}; run L65 first. "
        f"Files found: {list(raw_dir.iterdir())[:10]}"
    )


def _parse_carbontracker_netcdf(nc_path: Path) -> pd.DataFrame:
    """Parse CarbonTracker regionfluxes NetCDF into a tidy DataFrame.

    CT2022.regionfluxes_longterm.nc contains long-term mean fluxes per region.
    CT2022.regionfluxes_annual.nc contains annual totals per region.
    """
    print(f"[P65] reading NetCDF from {nc_path.name}")
    try:
        import xarray as xr
    except ImportError:
        raise ImportError(
            "xarray is required for NetCDF processing. "
            "Install with: pip install xarray netCDF4"
        )

    ds = xr.open_dataset(nc_path)
    print(f"[P65]   dimensions: {dict(ds.dims)}")
    print(f"[P65]   variables: {list(ds.data_vars)}")

    # Convert to DataFrame: each variable becomes a column, dimensions become index
    df = ds.to_dataframe().reset_index()
    ds.close()

    # Look for time dimension
    time_col = next((c for c in df.columns if "time" in c.lower()), None)
    if time_col:
        df = df.rename(columns={time_col: "date"})
        df["date"] = pd.to_datetime(df["date"], utc=True)

    region_col = next((c for c in df.columns if "region" in c.lower()), None)
    flux_cols = [c for c in df.columns if "flux" in c.lower()]

    print(f"[P65]   {len(df)} rows, {len(df.columns)} cols")
    if flux_cols:
        print(f"[P65]   flux variables: {flux_cols}")

    df["units"] = "PgC_per_year"  # CarbonTracker flux units
    return df


def _parse_carbontracker_txt(path: Path) -> pd.DataFrame:
    """Parse CarbonTracker global total monthly TXT.

    Format (example):
      # Header lines...
      # year 1 2 3 ... 12
      2000 1.23 1.45 ... 0.98
    Positive = flux into atmosphere; negative = uptake.
    """
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()

    # Skip comment lines, collect data lines
    data_lines = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        data_lines.append(line)

    records = []
    for line in data_lines:
        parts = line.split()
        try:
            year = int(parts[0])
            values = [float(v) for v in parts[1:]]
            if len(values) == 12:
                for month, val in enumerate(values, 1):
                    records.append({
                        "year": year,
                        "month": month,
                        "flux_total_pgc_per_month": val,
                    })
        except (ValueError, IndexError):
            continue

    if not records:
        raise RuntimeError(f"No valid data parsed from {path.name}")

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    df["units"] = "PgC_per_month"
    return df.sort_values("date").reset_index(drop=True)


def _parse_component_txt(comp_dir: Path, component: str) -> pd.DataFrame:
    """Parse per-component monthly TXT if available."""
    candidates = sorted(comp_dir.glob(f"carbontracker_{component}_total_*.txt"))
    if not candidates:
        return pd.DataFrame()
    path = candidates[-1]
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()

    records = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        try:
            year = int(parts[0])
            values = [float(v) for v in parts[1:]]
            if len(values) == 12:
                for month, val in enumerate(values, 1):
                    records.append({"year": year, "month": month, f"flux_{component}": val})
        except (ValueError, IndexError):
            continue
    return pd.DataFrame(records)


def main() -> Path:
    raw_path = _find_latest_raw()
    raw_dir = raw_path.parent
    print(f"[P65] reading {raw_path.name}")

    # 2026-07-04: check file type
    is_netcdf = raw_path.suffix in (".nc", ".nc4")

    if is_netcdf:
        df = _parse_carbontracker_netcdf(raw_path)
    else:
        df = _parse_carbontracker_txt(raw_path)

        # Merge in per-component totals if available (legacy TXT only)
        for comp in ["land", "ocean", "fossil", "wildfire", "background"]:
            comp_df = _parse_component_txt(raw_dir, comp)
            if not comp_df.empty:
                df = df.merge(comp_df, on=["year", "month"], how="left")
                print(f"[P65]   merged {comp} component ({len(comp_df)} rows)")

        df["units"] = "PgC_per_month"
        df = df.dropna(subset=["flux_total_pgc_per_month"])
    if is_netcdf:
        print(f"[P65] processed {len(df):,} NetCDF rows "
              f"(file: {raw_path.name})")
    else:
        print(f"[P65] processed {len(df):,} monthly rows "
              f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P65] wrote {out_path}  ({len(df):,} rows)")

    # Headline (legacy TXT only)
    if not is_netcdf and "flux_total_pgc_per_month" in df.columns:
        total_annual = df.groupby("year")["flux_total_pgc_per_month"].sum()
        if not total_annual.empty:
            print(f"[P65] mean annual net flux: {total_annual.mean():.2f} PgC/yr")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="NOAA CarbonTracker CT2022 regional CO2 fluxes (NetCDF). "
              "Text summaries removed from NOAA FTP (2026-07-04). "
              "Units: PgC/year. Components included in NetCDF variables.",
    )
    return out_path


if __name__ == "__main__":
    main()