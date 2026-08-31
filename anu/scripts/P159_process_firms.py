# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P159 — Process NASA FIRMS global fire detections into country-level monthly counts.

Input:  data/raw/firms/*.csv  (per-window MODIS + VIIRS fire detections)
Output: data/processed/firms_monthly.parquet
Aux:   data/lookup/ne_110m_countries.geojson  (Natural Earth, auto-downloaded)

Schema:
    iso_a2             : ISO 3166-1 alpha-2
    country_name       : string
    year               : int
    month              : int
    modis_fires        : int (MODIS fire detections)
    viirs_fires        : int (VIIRS NOAA-21 fire detections)
    total_fires        : int
    source_id, extracted_at, processed_at

Method:
  1. Download Natural Earth 110m country boundaries (once, cached)
  2. Load all FIRMS fire CSVs (lat, lon, date, satellite)
  3. Spatial join: point-in-polygon via geopandas
  4. Aggregate to country x year-month fire counts
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes
from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "FIRMS"
SERIES_ID = "firms_monthly"
NE_110M_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/"
    "geojson/ne_110m_admin_0_countries.geojson"
)
NE_CACHE = (
    Path(__file__).resolve().parent.parent
    / "data" / "lookup" / "ne_110m_countries.geojson"
)


def _ensure_country_boundaries() -> gpd.GeoDataFrame:
    """Download (if needed) and load Natural Earth 110m country boundaries."""
    if not NE_CACHE.exists():
        NE_CACHE.parent.mkdir(parents=True, exist_ok=True)
        print(f"[P159] downloading Natural Earth 110m countries...")
        raw = http_get_bytes(NE_110M_URL)
        NE_CACHE.write_bytes(raw)
        print(f"[P159]   saved {NE_CACHE} ({NE_CACHE.stat().st_size:,} bytes)")
    else:
        print(f"[P159] using cached {NE_CACHE.name}")

    gdf = gpd.read_file(NE_CACHE)
    # Keep only needed columns
    cols = ["ISO_A2", "NAME", "geometry"]
    gdf = gdf[[c for c in cols if c in gdf.columns]]
    gdf = gdf.rename(columns={"ISO_A2": "iso_a2", "NAME": "country_name"})
    gdf["iso_a2"] = gdf["iso_a2"].fillna("--")
    # Convert to a projected CRS for faster spatial join (optional)
    return gdf


def _load_fire_csvs(firms_dir: Path) -> pd.DataFrame:
    """Load all FIRMS CSV files into a single DataFrame."""
    csvs = sorted(firms_dir.glob("*.csv"))
    if not csvs:
        raise FileNotFoundError(f"No FIRMS CSV files in {firms_dir}; run L159 first.")

    frames = []
    for fp in csvs:
        # Infer satellite from filename: MODIS_YYYY-MM-DD_10d.csv or VIIRS_NOAA21_...
        fname = fp.name
        if fname.startswith("MODIS"):
            satellite = "MODIS"
        elif fname.startswith("VIIRS"):
            satellite = "VIIRS_NOAA21"
        else:
            satellite = "unknown"

        try:
            df = pd.read_csv(fp)
        except Exception as e:
            print(f"[P159] WARNING: could not read {fp.name}: {e}")
            continue

        if len(df) == 0:
            continue

        df["satellite"] = satellite

        # Parse date
        if "acq_date" in df.columns:
            df["acq_date"] = pd.to_datetime(df["acq_date"], errors="coerce")

        # Keep only needed columns
        keep = ["latitude", "longitude", "acq_date", "satellite"]
        df = df[[c for c in keep if c in df.columns]]
        frames.append(df)

    if not frames:
        raise RuntimeError("No valid fire data in any CSV file.")

    combined = pd.concat(frames, ignore_index=True)
    # Drop rows with missing lat/lon
    combined = combined.dropna(subset=["latitude", "longitude"])
    print(f"[P159] loaded {len(combined):,} fire detections from {len(frames)} files")
    return combined


def _spatial_join(
    fires: pd.DataFrame, countries: gpd.GeoDataFrame
) -> pd.DataFrame:
    """Spatial join: assign each fire detection to a country."""
    # Build Point geometries
    geometry = [Point(lon, lat) for lon, lat in zip(fires["longitude"], fires["latitude"])]
    fires_gdf = gpd.GeoDataFrame(fires, geometry=geometry, crs="EPSG:4326")

    # Spatial join (point-in-polygon)
    joined = gpd.sjoin(fires_gdf, countries, how="left", predicate="within")
    # NaN iso_a2 = fires in the ocean or outside any polygon
    joined["iso_a2"] = joined["iso_a2"].fillna("--")
    joined["country_name"] = joined["country_name"].fillna("Ocean / Unassigned")
    return pd.DataFrame(joined.drop(columns="geometry"))


def _aggregate(fires: pd.DataFrame) -> pd.DataFrame:
    """Aggregate to country x year-month."""
    if "acq_date" not in fires.columns:
        raise ValueError("Missing acq_date column in fire data.")
    fires["year"] = fires["acq_date"].dt.year
    fires["month"] = fires["acq_date"].dt.month
    fires = fires.dropna(subset=["year", "month"])
    fires["year"] = fires["year"].astype(int)
    fires["month"] = fires["month"].astype(int)

    # Count MODIS vs VIIRS separately
    modis = fires[fires["satellite"] == "MODIS"]
    viirs = fires[fires["satellite"] == "VIIRS_NOAA21"]

    modis_counts = (
        modis.groupby(["iso_a2", "country_name", "year", "month"])
        .size()
        .reset_index(name="modis_fires")
    )
    viirs_counts = (
        viirs.groupby(["iso_a2", "country_name", "year", "month"])
        .size()
        .reset_index(name="viirs_fires")
    )

    result = pd.merge(modis_counts, viirs_counts, how="outer", on=["iso_a2", "country_name", "year", "month"])
    result["modis_fires"] = result["modis_fires"].fillna(0).astype(int)
    result["viirs_fires"] = result["viirs_fires"].fillna(0).astype(int)
    result["total_fires"] = result["modis_fires"] + result["viirs_fires"]
    result = result.sort_values("total_fires", ascending=False).reset_index(drop=True)
    return result


def main() -> Path:
    # --- 1. Country boundaries ---
    print("[P159] loading country boundaries...")
    countries = _ensure_country_boundaries()
    print(f"[P159]   {len(countries)} country polygons")

    # --- 2. Load fire data ---
    firms_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "firms"
    fires = _load_fire_csvs(firms_dir)

    # --- 3. Spatial join ---
    print("[P159] spatial join (point-in-polygon)...")
    fires = _spatial_join(fires, countries)

    # --- 4. Aggregate ---
    print("[P159] aggregating by country x month...")
    monthly = _aggregate(fires)
    n_countries = monthly["iso_a2"].nunique()
    n_months = monthly.groupby(["year", "month"]).ngroups
    print(f"[P159]   {len(monthly)} rows: {n_countries} countries, {n_months} months")

    monthly = attach_provenance_columns(monthly, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    monthly.to_parquet(out_path, index=False)
    print(f"[P159] wrote {out_path}  ({len(monthly)} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=list(firms_dir.glob("*.csv")),
        out_path=out_path,
        n_rows=len(monthly),
        notes=f"Country-level fire counts via geopandas spatial join on "
              f"Natural Earth 110m boundaries. FIRMS country endpoint 400 as of 2026-07.",
    )
    return out_path


if __name__ == "__main__":
    main()