# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P66 -- Process HURDAT2 Atlantic best-track data into per-storm + per-season parquet.

Input:  data/raw/hurdat2/hurdat2_*.txt
Output: data/processed/hurdat2_storms.parquet
        data/processed/hurdat2_seasons.parquet

HURDAT2 format: header lines (AL##, name, n_entries) followed by 6-hourly
track points with winds, pressure, and classification.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "HURDAT2"
HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"

# Saffir-Simpson thresholds (knots)
SS_THRESHOLDS = [0, 34, 64, 83, 96, 113, 137, np.inf]
SS_LABELS = ["TD", "TS", "Cat1", "Cat2", "Cat3", "Cat4", "Cat5"]


def _find_latest_raw() -> Path:
    raw_dir = HERE / "data" / "raw" / "hurdat2"
    candidates = sorted(raw_dir.glob("hurdat2_atlantic_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No HURDAT2 Atlantic file in {raw_dir}; run L66 first.")
    return candidates[-1]


def _parse_hurdat2(path: Path) -> pd.DataFrame:
    """Parse HURDAT2 format into per-observation dataframe.

    HURDAT2 format:
      AL011851,              UNNAMED,     1,
      18510825, 0000,  , HU, 28.0N,  94.8W,  80, -999, -999, -999, -999, ...
      ... (one line per 6-hourly observation)
      AL021851,              UNNAMED,     2,
      ...
    """
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()

    records = []
    current_storm = None

    for line in lines:
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",")]

        if len(parts) <= 6 and parts[0].startswith(("AL", "EP", "CP")):
            # Header line
            current_storm = {
                "sid": parts[0].strip(),
                "name": parts[1].strip(),
                "n_entries": int(parts[2].strip()) if len(parts) > 2 else 0,
            }
            continue

        if current_storm and len(parts) >= 7:
            # Data line
            try:
                date_str = parts[0].strip()
                time_str = parts[1].strip()
                status = parts[3].strip() if len(parts) > 3 else ""
                lat_str = parts[4].strip() if len(parts) > 4 else ""
                lon_str = parts[5].strip() if len(parts) > 5 else ""
                wind_str = parts[6].strip() if len(parts) > 6 else ""
                pres_str = parts[7].strip() if len(parts) > 7 else ""

                # Parse lat
                lat = None
                if lat_str and lat_str != "-999":
                    lat = float(lat_str[:-1])
                    if lat_str.endswith("S"):
                        lat = -lat

                # Parse lon
                lon = None
                if lon_str and lon_str != "-999":
                    lon = float(lon_str[:-1])
                    if lon_str.endswith("W"):
                        lon = -lon

                # Parse wind
                wind_kt = None
                if wind_str and wind_str != "-999":
                    wind_kt = int(wind_str)

                # Parse pressure
                pres_mb = None
                if pres_str and pres_str != "-999":
                    pres_mb = int(pres_str)

                # Parse date
                year = int(date_str[:4]) if len(date_str) >= 4 else None
                month = int(date_str[4:6]) if len(date_str) >= 6 else None
                day = int(date_str[6:8]) if len(date_str) >= 8 else None

                records.append({
                    "sid": current_storm["sid"],
                    "name": current_storm["name"],
                    "date": f"{date_str}",
                    "year": year,
                    "month": month,
                    "day": day,
                    "hour": int(time_str[:2]) if time_str else 0,
                    "status": status,
                    "lat": lat,
                    "lon": lon,
                    "wind_kt": wind_kt,
                    "pres_mb": pres_mb,
                    "abs_lat": abs(lat) if lat is not None else None,
                })
            except (ValueError, IndexError) as e:
                continue

    return pd.DataFrame(records)


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P66] reading {raw_path.name}")

    obs = _parse_hurdat2(raw_path)
    print(f"[P66] parsed {len(obs):,} observations, {obs['sid'].nunique():,} unique storms")

    # Per-storm aggregates
    storms = obs.groupby("sid").agg(
        name=("name", "first"),
        year=("year", "min"),
        n_obs=("sid", "count"),
        max_wind_kt=("wind_kt", "max"),
        min_pres_mb=("pres_mb", "min"),
        max_abs_lat=("abs_lat", "max"),
        first_date=("date", "min"),
        last_date=("date", "max"),
    ).reset_index()

    storms["basin"] = storms["sid"].str[:2].map({"AL": "NA", "EP": "EP", "CP": "CP"})
    storms["season"] = storms["year"].astype(int)
    storms["category"] = pd.cut(
        storms["max_wind_kt"], bins=SS_THRESHOLDS, labels=SS_LABELS, right=False
    )
    storms["is_hurricane"] = storms["max_wind_kt"] >= 64
    storms["is_major"] = storms["max_wind_kt"] >= 96
    storms["is_named"] = storms["max_wind_kt"] >= 34

    # ACE (Accumulated Cyclone Energy) per storm
    # ACE = sum of (wind_kt^2 / 10000) for synoptic hours when TS+
    ace_df = obs.copy()
    ace_df["is_synoptic"] = ace_df["hour"].isin([0, 6, 12, 18])
    ace_df["ace_contrib"] = np.where(
        (ace_df["is_synoptic"]) & (ace_df["wind_kt"] >= 35),
        (ace_df["wind_kt"] ** 2) / 10000.0,
        0.0,
    )
    ace = ace_df.groupby("sid")["ace_contrib"].sum().reset_index()
    ace.columns = ["sid", "ace"]
    storms = storms.merge(ace, on="sid", how="left")
    storms["ace"] = storms["ace"].fillna(0.0)

    storms = attach_provenance_columns(storms, source_ids=[SOURCE_ID])

    # Per-season aggregates
    seasons = storms.groupby(["basin", "season"]).agg(
        n_storms_total=("sid", "count"),
        n_named=("is_named", "sum"),
        n_hurricanes=("is_hurricane", "sum"),
        n_major=("is_major", "sum"),
        ace_basin=("ace", "sum"),
        mean_max_wind_kt=("max_wind_kt", "mean"),
        max_max_wind_kt=("max_wind_kt", "max"),
        max_abs_lat_in_basin=("max_abs_lat", "max"),
    ).reset_index()
    seasons["frac_major_of_hurr"] = seasons["n_major"] / seasons["n_hurricanes"].replace(0, np.nan)
    seasons = attach_provenance_columns(seasons, source_ids=[SOURCE_ID])

    out_storms = PROC / "hurdat2_storms.parquet"
    out_seasons = PROC / "hurdat2_seasons.parquet"
    storms.to_parquet(out_storms, index=False)
    seasons.to_parquet(out_seasons, index=False)

    print(f"[P66] wrote {out_storms} ({len(storms):,} storms)")
    print(f"[P66] wrote {out_seasons} ({len(seasons):,} basin-seasons)")

    # Headlines
    recent = storms[storms["season"] >= 2015]
    print(f"[P66] storms since 2015: {len(recent):,}; "
          f"hurricanes: {recent['is_hurricane'].sum():,}; "
          f"major: {recent['is_major'].sum():,}")

    stamp_processed("hurdat2_storms", [SOURCE_ID], [raw_path], out_storms, len(storms),
                     notes="HURDAT2 Atlantic best-track per-storm aggregates")
    stamp_processed("hurdat2_seasons", [SOURCE_ID], [raw_path], out_seasons, len(seasons),
                     notes="HURDAT2 per-basin-season aggregates")
    return out_seasons


if __name__ == "__main__":
    main()