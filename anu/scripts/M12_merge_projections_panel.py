# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M12 — Merge Study 12 Climate Projections Panel.
NEX-GDDP downscaled CMIP6 sample + WB CCKP country profiles.
Output: data/merged/STUDY_12_projections_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_12_projections_panel.parquet"


def load_nex_gddp() -> pd.DataFrame:
    # Try ensemble (Wave 3) first, fall back to old GFDL-only
    paths = [
        PROCESSED / "nex_gddp_ensemble.parquet",
        PROCESSED / "nex_gddp_gfdl_ssp245.parquet",
    ]
    for path in paths:
        if path.exists():
            df = pd.read_parquet(path)
            if df.empty:
                continue
            df["source"] = "nex_gddp"
            df["schema_type"] = "cmip6_downscaled"
            # Ensure standard columns
            if "model" not in df.columns:
                df["model"] = "GFDL-ESM4"
            if "scenario" not in df.columns:
                df["scenario"] = "ssp245"
            print(f"  nex_gddp        {len(df):>6} rows  ({path.name})")
            return df
    return None


def load_wb_cckp() -> pd.DataFrame:
    path = PROCESSED / "wb_cckp.parquet"
    if not path.exists():
        return None
    df = pd.read_parquet(path)
    if df.empty:
        return df
    df["source"] = "wb_cckp"
    df["schema_type"] = "country_profile"
    print(f"  wb_cckp         {len(df):>6} rows")
    return df


def main():
    print("[M12] Building Projections panel...")
    frames = []
    for loader, label in [(load_nex_gddp, "nex_gddp"), (load_wb_cckp, "wb_cckp")]:
        try:
            df = loader()
            if df is not None and not df.empty:
                frames.append(df)
        except FileNotFoundError:
            print(f"  {label:<20} SKIP (missing)")
        except Exception as e:
            print(f"  {label:<20} ERROR: {e}")

    if not frames:
        print("[M12] No data")
        return

    panel = pd.concat(frames, ignore_index=True, sort=False)
    for dc in ["date", "year"]:
        if dc in panel.columns:
            try:
                panel[dc] = pd.to_datetime(panel[dc], errors="coerce")
            except Exception:
                pass

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M12] Wrote {OUT} ({len(panel):,} rows, {len(panel.columns)} cols)")


if __name__ == "__main__":
    main()