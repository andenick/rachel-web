# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M05 — Merge Study 05 Cryosphere Integrated Panel.
Sea ice + ice volume + ice sheet mass balance + permafrost + snow.
Phase B: added MODIS snow cover.
Output: data/merged/STUDY_05_cryo_panel.parquet
Schema: long format — date, hemisphere, variable, value, source, units, year, month
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_05_cryo_panel.parquet"


def load_nsidc_monthly() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "nsidc_seaice_monthly.parquet")
    if df.empty:
        return df
    rows = []
    for _, r in df.iterrows():
        hem = r["hemisphere"].lower()
        suffix = "nh" if hem == "n" else "sh"
        rows.append({"date": r["date"], "hemisphere": hem,
                     "variable": f"sea_ice_extent_mean_{suffix}", "value": r["extent_km2_mean"],
                     "source": "nsidc_sea_ice_index", "units": "km2",
                     "year": r.get("year"), "month": r.get("month")})
    return pd.DataFrame(rows)


def load_nsidc_annual() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "nsidc_seaice_annual.parquet")
    if df.empty:
        return df
    rows = []
    for _, r in df.iterrows():
        hem = r["hemisphere"].lower()
        suffix = "nh" if hem == "n" else "sh"
        for var, col in [("sea_ice_annual_min", "annual_min_km2"),
                         ("sea_ice_annual_max", "annual_max_km2")]:
            rows.append({"date": pd.Timestamp(year=int(r["year"]), month=1, day=1),
                         "hemisphere": hem, "variable": f"{var}_{suffix}",
                         "value": r[col], "source": "nsidc_sea_ice_index", "units": "km2",
                         "year": int(r["year"]), "month": 1})
    return pd.DataFrame(rows)


def load_piomas() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "piomas_ice_volume.parquet")
    if df.empty:
        return df
    out = df[["date", "year", "month", "volume_1000km3"]].copy()
    out["variable"] = "arctic_ice_volume"
    out["source"] = "piomas"
    out["units"] = "1000_km3"
    out["hemisphere"] = "n"
    out = out.rename(columns={"volume_1000km3": "value"})
    return out


def load_promice() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "promice_mass_balance.parquet")
    if df.empty:
        return df
    rows = []
    for _, r in df.iterrows():
        for var, col in [("greenland_mass_balance", "mass_balance_Gt"),
                         ("greenland_smb", "smb_Gt"),
                         ("greenland_discharge", "discharge_Gt"),
                         ("greenland_basal_mb", "basal_mb_Gt")]:
            if pd.notna(r[col]):
                rows.append({"date": r["date"], "year": r.get("year"), "month": r.get("month"),
                             "variable": var, "value": r[col],
                             "source": "promice", "units": "Gt",
                             "hemisphere": "n", "record_type": r.get("record_type")})
    return pd.DataFrame(rows)


def load_osi_saf() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "osi_saf_monthly.parquet")
    if df.empty:
        return df
    rows = []
    for _, r in df.iterrows():
        hem = r["hemisphere"].lower() if pd.notna(r["hemisphere"]) else "unknown"
        for var, col in [("sea_ice_extent", "ice_extent_km2"),
                         ("sea_ice_area", "ice_area_km2")]:
            if col in df.columns and pd.notna(r[col]):
                rows.append({"date": r["date"], "hemisphere": hem,
                             "variable": var, "value": r[col],
                             "source": "osi_saf", "units": "km2",
                             "year": r["date"].year if hasattr(r["date"], 'year') else None,
                             "month": r["date"].month if hasattr(r["date"], 'month') else None})
    return pd.DataFrame(rows)


def load_modis_snow() -> pd.DataFrame:
    """Load MODIS snow cover fraction (MOD10A1)."""
    path = PROCESSED / "mod10a1_snow_cover.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    rows = []
    for _, r in df.iterrows():
        rows.append({"date": r["date"], "hemisphere": "global",
                     "variable": "snow_fraction_modis", "value": r["snow_fraction"],
                     "source": "modis_mod10a1", "units": "fraction",
                     "year": r["date"].year, "month": r["date"].month})
    return pd.DataFrame(rows)


def main():
    print("[M05] Building Cryosphere panel...")
    frames = []
    for loader, label in [(load_nsidc_monthly, "nsidc_monthly"),
                           (load_nsidc_annual, "nsidc_annual"),
                           (load_piomas, "piomas"),
                           (load_promice, "promice"),
                           (load_osi_saf, "osi_saf"),
                           (load_modis_snow, "modis_snow")]:
        try:
            df = loader()
            print(f"  {label:<20} {len(df):>6} rows")
            if not df.empty:
                frames.append(df)
        except FileNotFoundError:
            print(f"  {label:<20} SKIP (missing)")
        except Exception as e:
            print(f"  {label:<20} ERROR: {e}")

    if not frames:
        print("[M05] No data to merge")
        return

    panel = pd.concat(frames, ignore_index=True)
    # Ensure date is datetime
    if "date" in panel.columns:
        panel["date"] = pd.to_datetime(panel["date"], utc=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M05] Wrote {OUT} ({len(panel):,} rows, {len(panel.columns)} cols)")
    print(f"[M05] Date range: {panel['date'].min()} to {panel['date'].max()}")
    print(f"[M05] Variables: {sorted(panel['variable'].unique())}")


if __name__ == "__main__":
    main()