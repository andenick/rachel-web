# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M16 — Merge Study 16 Socio-Climate Vulnerability Panel.
YPCCC climate opinion + GEDI forest structure + MODIS LAI + MODIS land cover + EM-DAT.
Phase B: added GEDI canopy height, MODIS LAI, MODIS land cover, EM-DAT disasters.
Output: data/merged/STUDY_16_socio_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_16_socio_panel.parquet"


def load_ypccc() -> pd.DataFrame:
    path = PROCESSED / "ypccc_opinion.parquet"
    if not path.exists():
        print(f"  ypccc           SKIP (missing)")
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["source"] = "ypccc"
    df["schema_type"] = "opinion_survey"
    print(f"  ypccc           {len(df):>6} rows")
    return df


def load_gedi() -> pd.DataFrame:
    """Load GEDI canopy structure metrics (observation density + elevation stddev)."""
    path = PROCESSED / "gedi_canopy_height.parquet"
    if not path.exists():
        print(f"  gedi            SKIP (missing)")
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["source"] = "gedi"
    df["schema_type"] = "forest_structure"
    print(f"  gedi            {len(df):>6} rows")
    return df


def load_modis_lai() -> pd.DataFrame:
    """Load MODIS leaf area index (MCD15A3H)."""
    path = PROCESSED / "mcd15a3h_lai_global.parquet"
    if not path.exists():
        print(f"  modis_lai       SKIP (missing)")
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["source"] = "modis_mcd15a3h"
    df["schema_type"] = "vegetation_index"
    df["variable"] = "leaf_area_index"
    print(f"  modis_lai       {len(df):>6} rows")
    return df


def load_modis_lc() -> pd.DataFrame:
    """Load MODIS land cover fractions (MCD12Q1)."""
    path = PROCESSED / "mcd12q1_land_cover.parquet"
    if not path.exists():
        print(f"  modis_lc        SKIP (missing)")
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["source"] = "modis_mcd12q1"
    df["schema_type"] = "land_cover_fraction"
    print(f"  modis_lc        {len(df):>6} rows")
    return df


def load_emdat() -> pd.DataFrame:
    """Load EM-DAT disaster database — included in socio panel for impact context."""
    path = PROCESSED / "emdat_disasters.parquet"
    if not path.exists():
        print(f"  emdat           SKIP (missing)")
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["source"] = "emdat"
    df["schema_type"] = "disaster_event"
    print(f"  emdat           {len(df):>6} rows")
    return df


def main():
    print("[M16] Building Socio-Climate panel...")
    frames = []
    for loader, label in [(load_ypccc, "ypccc"), (load_gedi, "gedi"),
                           (load_modis_lai, "modis_lai"), (load_modis_lc, "modis_lc"),
                           (load_emdat, "emdat")]:
        try:
            df = loader()
            if not df.empty:
                frames.append(df)
        except FileNotFoundError:
            print(f"  {label:<20} SKIP (missing)")
        except Exception as e:
            print(f"  {label:<20} ERROR: {e}")

    # Note: ND-GAIN, Lancet Countdown, IDMC Displacement, FAOSTAT have raw data
    # but processors were not run. Skipped. See A1_GAP_PROCESSORS_REPORT.md.

    if not frames:
        print("[M16] No data")
        return

    panel = pd.concat(frames, ignore_index=True, sort=False)
    for dc in ["date"]:
        if dc in panel.columns:
            try:
                panel[dc] = pd.to_datetime(panel[dc], errors="coerce")
            except Exception:
                pass

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M16] Wrote {OUT} ({len(panel):,} rows, {len(panel.columns)} cols)")
    if "source" in panel.columns:
        print(f"[M16] Sources: {sorted(panel['source'].unique())}")


if __name__ == "__main__":
    main()