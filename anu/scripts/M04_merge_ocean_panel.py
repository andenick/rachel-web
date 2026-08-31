# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M04 — Merge Study 04 Ocean Heat Content + SST Ensemble.
SST + OHC from multiple sources into a long-format panel.
Phase B: added AIRS CO surrogate (atmospheric column CO, 500 hPa).
Output: data/merged/STUDY_04_ocean_panel.parquet
"""
from pathlib import Path
import pandas as pd
import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_04_ocean_panel.parquet"


def load_hadisst() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "hadisst_monthly.parquet")
    if df.empty:
        return df
    out = df[["date", "year", "month", "sst_c", "source_id"]].copy()
    out["variable"] = "sst"
    out["source"] = "hadisst"
    out["units"] = "degC"
    out["value"] = out["sst_c"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def load_ersst() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "ersst_v5_monthly.parquet")
    if df.empty:
        return df
    out = df[["date", "year", "month", "sst_c", "source_id"]].copy()
    out["variable"] = "sst"
    out["source"] = "ersst_v5"
    out["units"] = "degC"
    out["value"] = out["sst_c"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def load_noaa_ohc() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "noaa_ohc_annual.parquet")
    if df.empty:
        return df
    rows = []
    var_map = {
        "ohc_world_10e22J": ("ohc_world", "10e22_J"),
        "ohc_nh_10e22J": ("ohc_nh", "10e22_J"),
        "ohc_sh_10e22J": ("ohc_sh", "10e22_J"),
        "ohc_world_zj": ("ohc_world", "ZJ"),
        "ohc_nh_zj": ("ohc_nh", "ZJ"),
        "ohc_sh_zj": ("ohc_sh", "ZJ"),
    }
    for _, r in df.iterrows():
        yr = int(r["year"])
        for col, (var, unit) in var_map.items():
            if col in df.columns and pd.notna(r[col]):
                rows.append({"date": pd.Timestamp(year=yr, month=1, day=1),
                             "year": yr, "month": 1,
                             "variable": var, "value": r[col],
                             "source": "noaa_ohc", "units": unit})
    return pd.DataFrame(rows)


def load_iap_ohc() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "iap_ohc_monthly.parquet")
    if df.empty:
        return df
    out = df[["date", "year", "month", "ohc_zj", "source_id"]].copy()
    out["variable"] = "ohc_world"
    out["source"] = "iap"
    out["units"] = "ZJ"
    out["value"] = out["ohc_zj"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def load_glodap() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "glodap_surface_temp_annual.parquet")
    if df.empty:
        return df
    out = df[["year", "temp_c", "source_id"]].copy()
    out["date"] = out["year"].apply(lambda y: pd.Timestamp(year=int(y), month=1, day=1))
    out["month"] = 1
    out["variable"] = "surface_temp"
    out["source"] = "glodap"
    out["units"] = "degC"
    out["value"] = out["temp_c"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def load_soda() -> pd.DataFrame:
    df = pd.read_parquet(PROCESSED / "soda_temp_monthly.parquet")
    if df.empty:
        return df
    out = df[["date", "year", "month", "temp_c", "source_id"]].copy()
    out["variable"] = "sst"
    out["source"] = "soda"
    out["units"] = "degC"
    out["value"] = out["temp_c"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def load_airs_co() -> pd.DataFrame:
    """Load AIRS CO surrogate (atmospheric column CO at ~500 hPa).
    Note: this is an atmospheric measurement, not oceanic, but included as
    a carbon-cycle atmospheric context variable."""
    path = PROCESSED / "airs_co2_surrogate.parquet"
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    out = df[df["n_valid_cells"] > 0].copy()
    out["year"] = out["date"].dt.year
    out["month"] = out["date"].dt.month
    out["variable"] = "co_vmr_500hPa"
    out["source"] = "airs_aqua"
    out["value"] = out["value"]
    return out[["date", "year", "month", "variable", "value", "source", "units"]]


def main():
    print("[M04] Building Ocean panel...")
    frames = []
    for loader, label in [(load_hadisst, "hadisst"), (load_ersst, "ersst_v5"),
                           (load_noaa_ohc, "noaa_ohc"), (load_iap_ohc, "iap_ohc"),
                           (load_glodap, "glodap"), (load_soda, "soda"),
                           (load_airs_co, "airs_co")]:
        try:
            df = loader()
            print(f"  {label:<15} {len(df):>6} rows")
            if not df.empty:
                frames.append(df)
        except FileNotFoundError:
            print(f"  {label:<15} SKIP (missing)")
        except Exception as e:
            print(f"  {label:<15} ERROR: {e}")

    if not frames:
        print("[M04] No data")
        return

    panel = pd.concat(frames, ignore_index=True)
    panel["date"] = pd.to_datetime(panel["date"], utc=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M04] Wrote {OUT} ({len(panel):,} rows)")
    print(f"[M04] Date range: {panel['date'].min()} to {panel['date'].max()}")
    print(f"[M04] Variables: {sorted(panel['variable'].unique())}")
    print(f"[M04] Sources: {sorted(panel['source'].unique())}")


if __name__ == "__main__":
    main()