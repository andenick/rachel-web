# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M06 — Merge Study 06 Water Cycle Panel.
Precipitation, ET, snow cover, drought indices + river discharge + soil moisture.
Phase B: added GRDC station catalog + SMAP soil moisture.
Output: data/merged/STUDY_06_water_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_06_water_panel.parquet"


def load_gpcc() -> pd.DataFrame:
    path = PROCESSED / "gpcc_monthly.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    if df.empty:
        return df
    out = df[["date", "year", "month", "precip_mm_per_day"]].copy()
    out["variable"] = "precipitation"
    out["source"] = "gpcc"
    out["units"] = "mm_per_day"
    out["value"] = out["precip_mm_per_day"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def load_rutgers_snow() -> pd.DataFrame:
    path = PROCESSED / "rutgers_snow_weekly.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    if df.empty:
        return df
    rows = []
    for _, r in df.iterrows():
        for var, col in [("snow_area", "snow_area_km2"),
                         ("snow_area", "snow_area_Mkm2")]:
            unit = "km2" if "km2" in col else "Mkm2"
            if col in df.columns and pd.notna(r[col]):
                rows.append({"date": r["date"], "year": r.get("year"), "week": r.get("week"),
                             "variable": var, "value": r[col], "source": "rutgers_snow",
                             "units": unit})
    return pd.DataFrame(rows)


def load_spei() -> pd.DataFrame:
    path = PROCESSED / "spei_monthly.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    if df.empty:
        return df
    out = df[["date", "year", "month", "spei_12"]].copy()
    out["variable"] = "drought_spei12"
    out["source"] = "spei"
    out["units"] = "index"
    out["value"] = out["spei_12"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def load_usdm() -> pd.DataFrame:
    path = PROCESSED / "usdm_weekly.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    if df.empty:
        return df
    rows = []
    for _, r in df.iterrows():
        for level in ["none", "d0", "d1", "d2", "d3", "d4"]:
            col = f"pct_area_{level}"
            if col in df.columns and pd.notna(r[col]):
                rows.append({"date": r["date"], "year": r.get("year"), "week": r.get("week"),
                             "variable": f"us_drought_{level}", "value": r[col],
                             "source": "usdm", "units": "pct"})
    return pd.DataFrame(rows)


def load_gleam() -> pd.DataFrame:
    path = PROCESSED / "gleam_access.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    if df.empty:
        return df
    if "note" in df.columns:
        print(f"   gleam: metadata only ({len(df)} row) — skipping")
        return pd.DataFrame()
    return df


# --- Phase B additions ---

def load_grdc_stations() -> pd.DataFrame:
    """Load GRDC river discharge station catalog — metadata only, no time series."""
    path = PROCESSED / "grdc_stations.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    # This is a station catalog — treat each station as a row with attributes
    rows = []
    for _, r in df.iterrows():
        rows.append({
            "date": pd.Timestamp("2020-01-01"),  # catalog snapshot date
            "year": 2020, "month": 1,
            "variable": "river_discharge_station",
            "value": r.get("lta_discharge", 0) if pd.notna(r.get("lta_discharge")) else 0,
            "source": "grdc",
            "units": "m3_per_s",
            "station": r.get("station", ""),
            "river": r.get("river", ""),
            "country": r.get("country", ""),
            "lat": r.get("lat"),
            "lon": r.get("lon"),
            "d_yrs": r.get("d_yrs"),
        })
    return pd.DataFrame(rows)


def load_smap_soil_moisture() -> pd.DataFrame:
    """Load SMAP global soil moisture."""
    path = PROCESSED / "smap_soil_moisture_global.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    out = df.copy()
    out["year"] = out["date"].dt.year
    out["month"] = out["date"].dt.month
    out["variable"] = "soil_moisture"
    out["source"] = "smap"
    out["value"] = out["value"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def main():
    print("[M06] Building Water Cycle panel...")
    frames = []
    for loader, label in [(load_gpcc, "gpcc"), (load_rutgers_snow, "rutgers_snow"),
                           (load_spei, "spei"), (load_usdm, "usdm"),
                           (load_gleam, "gleam"),
                           (load_grdc_stations, "grdc_stations"),
                           (load_smap_soil_moisture, "smap")]:
        try:
            df = loader()
            print(f"  {label:<20} {len(df):>6} rows")
            if not df.empty:
                frames.append(df)
        except FileNotFoundError:
            print(f"  {label:<20} SKIP (missing)")
        except Exception as e:
            print(f"  {label:<20} ERROR: {e}")

    # Note: CHIRPS, GPCP, CRU TS, PERSIANN, ERA5-Land, ESA CCI SM have raw data
    # but loaders were never run, so they are skipped. Reports: A1_GAP_PROCESSORS_REPORT.md.

    if not frames:
        print("[M06] No data")
        return

    panel = pd.concat(frames, ignore_index=True, sort=False)
    if "date" in panel.columns:
        panel["date"] = pd.to_datetime(panel["date"], utc=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M06] Wrote {OUT} ({len(panel):,} rows)")
    if "date" in panel.columns:
        valid = panel["date"].dropna()
        if len(valid) > 0:
            print(f"[M06] Date range: {valid.min()} to {valid.max()}")
    if "variable" in panel.columns:
        print(f"[M06] Variables: {sorted(panel['variable'].unique())}")
    if "source" in panel.columns:
        print(f"[M06] Sources: {sorted(panel['source'].unique())}")


if __name__ == "__main__":
    main()