# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P90 — Process IBTrACS v4 (330 MB CSV) to per-storm + per-season aggregates.

Strategy: chunked read (10M rows at a time) of just the columns we need,
build per-storm aggregates incrementally, then derive per-season tables.

Outputs:
- data/processed/ibtracs_storms.parquet — one row per storm
- data/processed/ibtracs_seasons.parquet — one row per (basin, year)
"""
from __future__ import annotations
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed


HERE = Path(__file__).resolve().parent.parent
RAW_DIR = HERE / "data" / "raw" / "ibtracs"
PROC = HERE / "data" / "processed"

USECOLS = ["SID", "SEASON", "BASIN", "NAME", "ISO_TIME",
            "NATURE", "LAT", "LON", "WMO_WIND", "WMO_PRES",
            "USA_WIND", "USA_PRES", "USA_SSHS"]

# Saffir-Simpson thresholds (knots)
SS_CAT1, SS_CAT2, SS_CAT3, SS_CAT4, SS_CAT5 = 64, 83, 96, 113, 137


def main() -> Path:
    raw = sorted(RAW_DIR.glob("ibtracs_all_*.csv"))[-1]
    print(f"[P90] reading {raw.name} (chunked)")

    # Read in chunks for memory; first 2 rows: header + units; skip units row
    chunks = pd.read_csv(raw, usecols=USECOLS, skiprows=[1], chunksize=500_000,
                          low_memory=False, na_values=[" ", ""],
                          dtype={"SID": "string", "BASIN": "string", "NAME": "string",
                                 "NATURE": "string", "ISO_TIME": "string"})

    per_storm_chunks = []
    n_rows_total = 0
    for i, chunk in enumerate(chunks):
        n_rows_total += len(chunk)
        # Coerce numeric
        for c in ["WMO_WIND", "USA_WIND", "WMO_PRES", "USA_PRES", "LAT", "LON", "USA_SSHS"]:
            chunk[c] = pd.to_numeric(chunk[c], errors="coerce")
        # Best-available wind: prefer WMO_WIND, else USA_WIND
        chunk["wind_kt"] = chunk["WMO_WIND"].fillna(chunk["USA_WIND"])
        chunk["pres_mb"] = chunk["WMO_PRES"].fillna(chunk["USA_PRES"])
        chunk["abs_lat"] = chunk["LAT"].abs()
        # Parse ISO_TIME for ACE filter (synoptic hours)
        chunk["dt"] = pd.to_datetime(chunk["ISO_TIME"], errors="coerce", utc=True)
        chunk["is_synoptic"] = chunk["dt"].dt.hour.isin([0, 6, 12, 18])
        # ACE contrib: wind^2 / 10000 if synoptic AND wind >= 35 AND NATURE in TS+
        chunk["ace_contrib"] = np.where(
            (chunk["is_synoptic"]) & (chunk["wind_kt"] >= 35),
            (chunk["wind_kt"] ** 2) / 10000.0, 0.0
        )
        # Per-storm aggregation (within chunk)
        agg = chunk.groupby("SID").agg(
            season=("SEASON", "first"),
            basin=("BASIN", "first"),
            name=("NAME", "first"),
            max_wind_kt=("wind_kt", "max"),
            min_pres_mb=("pres_mb", "min"),
            max_abs_lat=("abs_lat", "max"),
            n_obs=("dt", "count"),
            ace=("ace_contrib", "sum"),
            first_obs=("dt", "min"),
            last_obs=("dt", "max"),
        ).reset_index()
        per_storm_chunks.append(agg)
        print(f"[P90]   chunk {i}: {len(chunk):,} rows -> {len(agg)} unique SIDs")

    print(f"[P90] total rows read: {n_rows_total:,}")

    # Combine chunks and re-aggregate (storm SIDs may span chunks)
    combined = pd.concat(per_storm_chunks, ignore_index=True)
    storms = combined.groupby("SID").agg(
        season=("season", "first"),
        basin=("basin", "first"),
        name=("name", "first"),
        max_wind_kt=("max_wind_kt", "max"),
        min_pres_mb=("min_pres_mb", "min"),
        max_abs_lat=("max_abs_lat", "max"),
        n_obs=("n_obs", "sum"),
        ace=("ace", "sum"),
        first_obs=("first_obs", "min"),
        last_obs=("last_obs", "max"),
    ).reset_index()
    print(f"[P90] unique storms after re-aggregation: {len(storms):,}")

    # Saffir-Simpson category from max wind
    bins = [-np.inf, SS_CAT1, SS_CAT2, SS_CAT3, SS_CAT4, SS_CAT5, np.inf]
    labels = ["TD/TS", "Cat1", "Cat2", "Cat3", "Cat4", "Cat5"]
    storms["category"] = pd.cut(storms["max_wind_kt"], bins=bins, labels=labels, right=False)
    storms["is_hurricane"] = storms["max_wind_kt"] >= SS_CAT1
    storms["is_major"] = storms["max_wind_kt"] >= SS_CAT3
    storms["is_named"] = storms["max_wind_kt"] >= 35  # TS+

    storms = attach_provenance_columns(storms, source_ids=["IBTRACS_ALL"])

    # Per-season aggregation by basin
    seasons = storms.groupby(["basin", "season"]).agg(
        n_storms_total=("SID", "count"),
        n_named=("is_named", "sum"),
        n_hurricanes=("is_hurricane", "sum"),
        n_major=("is_major", "sum"),
        ace_basin=("ace", "sum"),
        mean_max_wind_kt=("max_wind_kt", "mean"),
        max_max_wind_kt=("max_wind_kt", "max"),
        max_abs_lat_in_basin=("max_abs_lat", "max"),
    ).reset_index()
    seasons["frac_major_of_hurr"] = seasons["n_major"] / seasons["n_hurricanes"].replace(0, np.nan)
    seasons = attach_provenance_columns(seasons, source_ids=["IBTRACS_ALL"])

    PROC.mkdir(parents=True, exist_ok=True)
    out_storms = PROC / "ibtracs_storms.parquet"
    out_seasons = PROC / "ibtracs_seasons.parquet"
    storms.to_parquet(out_storms, index=False)
    seasons.to_parquet(out_seasons, index=False)
    print(f"[P90] wrote {out_storms} ({len(storms):,} storms)")
    print(f"[P90] wrote {out_seasons} ({len(seasons):,} basin-seasons)")

    # Headlines
    recent = seasons[(seasons["season"] >= 2015) & (seasons["basin"] == "NA")]
    if not recent.empty:
        print(f"[P90] NA basin avg ACE 2015-: {recent['ace_basin'].mean():.1f}")
    global_recent = seasons[seasons["season"] >= 2020].groupby("season").agg(
        total_storms=("n_storms_total", "sum"),
        total_major=("n_major", "sum"),
        total_ace=("ace_basin", "sum"),
    )
    print(f"[P90] global recent seasons:")
    print(global_recent)

    stamp_processed("ibtracs_storms", ["IBTRACS_ALL"], [raw], out_storms, len(storms),
                     notes="Per-storm aggregates: max wind, min pres, ACE, category, poleward extent")
    stamp_processed("ibtracs_seasons", ["IBTRACS_ALL"], [raw], out_seasons, len(seasons),
                     notes="Per-basin-season aggregates")
    return out_seasons


if __name__ == "__main__":
    main()
