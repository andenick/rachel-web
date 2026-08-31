# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M11 — Merge Study 11 Extremes + Disasters Panel.
Flood events, fires, tornadoes, GFED emissions, EM-DAT disasters — stacked with source provenance.
Phase B: added EM-DAT disaster database (16,858 events).
Output: data/merged/STUDY_11_extremes_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_11_extremes_panel.parquet"


def load_dfo_flood() -> pd.DataFrame:
    path = PROCESSED / "dfo_flood_events.parquet"
    df = pd.read_parquet(path)
    if df.empty:
        return df
    # Fix empty/weird column names
    cols = list(df.columns)
    df.columns = [c if c and c.strip() else f"col_{i}" for i, c in enumerate(cols)]
    df["source"] = "dfo_flood"
    df["schema_type"] = "flood_event"
    print(f"  dfo_flood       {len(df):>6} rows")
    return df


def load_firms() -> pd.DataFrame:
    path = PROCESSED / "firms_monthly.parquet"
    df = pd.read_parquet(path)
    if df.empty:
        return df
    df["source"] = "firms"
    df["schema_type"] = "fire_monthly"
    # Make a date column
    if "year" in df.columns and "month" in df.columns:
        df["date"] = pd.to_datetime(df["year"].astype(str) + "-" + df["month"].astype(str) + "-01",
                                     errors="coerce")
    print(f"  firms           {len(df):>6} rows")
    return df


def load_gfed() -> pd.DataFrame:
    path = PROCESSED / "gfed5_monthly.parquet"
    df = pd.read_parquet(path)
    if df.empty:
        print(f"  gfed5           0 rows (empty)")
        return pd.DataFrame()
    df["source"] = "gfed5"
    df["schema_type"] = "emission_monthly"
    print(f"  gfed5           {len(df):>6} rows")
    return df


def load_spc_tornadoes() -> pd.DataFrame:
    path = PROCESSED / "spc_tornadoes.parquet"
    df = pd.read_parquet(path)
    if df.empty:
        return df
    df["source"] = "spc"
    df["schema_type"] = "tornado_event"
    # Standardize date
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    elif "yr" in df.columns:
        df["date"] = pd.to_datetime(
            df["yr"].astype(str) + "-" + df["mo"].astype(str).str.zfill(2) + "-" +
            df["dy"].astype(str).str.zfill(2), errors="coerce")
    print(f"  spc_tornadoes   {len(df):>6} rows")
    return df


def load_emdat() -> pd.DataFrame:
    """Load EM-DAT international disaster database."""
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
    print("[M11] Building Extremes + Disasters panel...")
    frames = []
    for loader, label in [(load_dfo_flood, "dfo_flood"), (load_firms, "firms"),
                           (load_gfed, "gfed5"), (load_spc_tornadoes, "spc_tornadoes"),
                           (load_emdat, "emdat")]:
        try:
            df = loader()
            if not df.empty:
                frames.append(df)
        except FileNotFoundError:
            print(f"  {label:<20} SKIP (missing)")
        except Exception as e:
            print(f"  {label:<20} ERROR: {e}")

    if not frames:
        print("[M11] No data")
        return

    panel = pd.concat(frames, ignore_index=True, sort=False)
    for dc in ["date", "start_date", "end_date"]:
        if dc in panel.columns:
            try:
                panel[dc] = pd.to_datetime(panel[dc], errors="coerce")
            except Exception:
                pass

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M11] Wrote {OUT} ({len(panel):,} rows, {len(panel.columns)} cols)")
    if "date" in panel.columns:
        valid_dates = panel["date"].dropna()
        if len(valid_dates) > 0:
            print(f"[M11] Date range: {valid_dates.min()} to {valid_dates.max()}")
    print(f"[M11] Sources: {sorted(panel['source'].unique())}")


if __name__ == "__main__":
    main()