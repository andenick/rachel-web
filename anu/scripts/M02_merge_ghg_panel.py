# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""M02 — Merge Study 02 GHG sources into long-format panel.

Phase B update: added TCCON station-level GHG column observations
(aggregated to monthly means) and AGAGE halocarbon species.
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_02_ghg_panel.parquet"

CONFIG = {
    "noaa_mlo_co2_monthly":     {"species": "CO2", "station": "MLO",     "units": "ppm", "source_id": "NOAA_MLO_CO2"},
    "noaa_global_co2_monthly":  {"species": "CO2", "station": "GLOBAL",  "units": "ppm", "source_id": "NOAA_GLOBAL_CO2"},
    "noaa_global_ch4_monthly":  {"species": "CH4", "station": "GLOBAL",  "units": "ppb", "source_id": "NOAA_GLOBAL_CH4"},
    "noaa_global_n2o_monthly":  {"species": "N2O", "station": "GLOBAL",  "units": "ppb", "source_id": "NOAA_GLOBAL_N2O"},
}


def load_tccon_monthly() -> pd.DataFrame:
    """Aggregate TCCON station-level data to monthly means per variable."""
    path = PROC / "tccon_stations.parquet"
    if not path.exists():
        print("  tccon            SKIP (missing)")
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    # Aggregate to station-monthly means
    agg = df.groupby(["year", "month", "station", "station_name", "lat", "lon", "variable"]).agg(
        concentration=("value", "mean"),
        n_obs=("value", "count"),
    ).reset_index()
    agg["date"] = pd.to_datetime(agg["year"].astype(str) + "-" + agg["month"].astype(str).str.zfill(2) + "-01")
    # Map variable names
    var_map = {"xco2": "CO2", "xch4": "CH4", "xco": "CO"}
    agg["species"] = agg["variable"].map(var_map).fillna(agg["variable"])
    agg["units"] = agg["variable"].map({"xco2": "ppm", "xch4": "ppb", "xco": "ppb"})
    agg["station_or_global"] = agg["station_name"]
    agg["source_id_series"] = "TCCON"
    agg["concentration_deseasonalized"] = pd.NA
    print(f"  tccon            {len(agg):>6} rows (monthly means from {len(df):,} obs)")
    return agg[["date", "year", "month", "species", "station_or_global",
                "concentration", "concentration_deseasonalized", "units", "source_id_series"]]


def load_agage_monthly() -> pd.DataFrame:
    """Load AGAGE halocarbon monthly means."""
    path = PROC / "agage_halocarbons.parquet"
    if not path.exists():
        print("  agage            SKIP (missing)")
        return pd.DataFrame()
    df = pd.read_parquet(path)
    # Rename columns to match GHG panel schema
    out = pd.DataFrame({
        "date": df["date"],
        "year": df["year"],
        "month": df["month"],
        "species": df["species"],
        "station_or_global": df["station"],
        "concentration": df["value"],
        "concentration_deseasonalized": pd.NA,
        "units": "ppt",
        "source_id_series": "AGAGE_NOAA_HATS",
    })
    print(f"  agage            {len(out):>6} rows ({out['species'].nunique()} species, {out['station_or_global'].nunique()} stations)")
    return out


def main() -> Path:
    frames = []
    # Core NOAA GHG
    for series, cfg in CONFIG.items():
        fpath = PROC / f"{series}.parquet"
        if not fpath.exists():
            print(f"  {series:<25} SKIP (missing)")
            continue
        df = pd.read_parquet(fpath)
        out = pd.DataFrame({
            "date": df["date"],
            "year": df["year"],
            "month": df["month"],
            "species": cfg["species"],
            "station_or_global": cfg["station"],
            "concentration": df["average"],
            "concentration_deseasonalized": df.get("deseasonalized", pd.Series([pd.NA] * len(df))),
            "units": cfg["units"],
            "source_id_series": cfg["source_id"],
        })
        frames.append(out)
        print(f"  {series:<25} {len(out):>6} rows")

    # Phase B additions
    frames.append(load_tccon_monthly())
    frames.append(load_agage_monthly())

    frames = [f for f in frames if not f.empty]
    if not frames:
        print("[M02] No data to merge")
        return None

    # Normalize timezones — some sources have UTC, others tz-naive
    for f in frames:
        if "date" in f.columns:
            f["date"] = pd.to_datetime(f["date"]).dt.tz_localize(None)

    panel = pd.concat(frames, ignore_index=True).sort_values(["species", "station_or_global", "date"]).reset_index(drop=True)

    source_ids = [c["source_id"] for c in CONFIG.values()] + ["TCCON", "AGAGE_NOAA_HATS"]
    panel = attach_provenance_columns(panel, source_ids=source_ids)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M02] wrote {OUT}  ({len(panel):,} rows, {panel['species'].nunique()} species, {panel['station_or_global'].nunique()} stations)")

    # Summary per species
    for species in sorted(panel["species"].unique()):
        s = panel[panel["species"] == species]
        if s.empty:
            continue
        latest_row = s.sort_values("date").iloc[-1]
        if pd.notna(latest_row.get("concentration")):
            print(f"[M02]   {species:10s}: {len(s):>8,} rows; latest {latest_row['date'].date()} = {latest_row['concentration']:.2f} {latest_row['units']} ({latest_row['station_or_global']})")
        else:
            print(f"[M02]   {species:10s}: {len(s):>8,} rows")

    stamp_processed(
        series_id="STUDY_02_ghg_panel",
        source_ids=source_ids,
        in_paths=[PROC / f"{s}.parquet" for s in CONFIG] + [PROC / "tccon_stations.parquet", PROC / "agage_halocarbons.parquet"],
        out_path=OUT,
        n_rows=len(panel),
        notes="Phase B: +TCCON station-monthly column CO2/CH4/CO, +AGAGE halocarbons (14 species). Core: NOAA MLO+Global CO2/CH4/N2O.",
    )
    return OUT


if __name__ == "__main__":
    main()
