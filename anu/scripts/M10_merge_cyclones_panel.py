# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M10 — Merge Study 10 Tropical Cyclones Panel.
Storm-level + seasonal aggregates from IBTrACS and HURDAT2.
Output: data/merged/STUDY_10_cyclones_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_10_cyclones_panel.parquet"


def load_table(filename, source_label):
    path = PROCESSED / filename
    if not path.exists():
        print(f"  {source_label:<20} SKIP (missing)")
        return None
    df = pd.read_parquet(path)
    if df.empty:
        print(f"  {source_label:<20} 0 rows")
        return None
    df["source"] = source_label
    schema_type = "seasonal" if "season" in filename else "storm"
    df["schema_type"] = schema_type
    print(f"  {source_label:<20} {len(df):>6} rows  [{schema_type}]")
    return df


def main():
    print("[M10] Building Tropical Cyclones panel...")
    sources = [
        ("ibtracs_storms.parquet", "ibtracs"),
        ("ibtracs_seasons.parquet", "ibtracs"),
        ("hurdat2_storms.parquet", "hurdat2"),
        ("hurdat2_seasons.parquet", "hurdat2"),
    ]

    frames = []
    for fname, label in sources:
        df = load_table(fname, label)
        if df is not None:
            frames.append(df)

    if not frames:
        print("[M10] No data")
        return

    panel = pd.concat(frames, ignore_index=True, sort=False)
    # Standardize date columns
    for dc in ["date", "first_date", "last_date", "first_obs", "last_obs"]:
        if dc in panel.columns:
            try:
                panel[dc] = pd.to_datetime(panel[dc], errors="coerce")
            except Exception:
                pass

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M10] Wrote {OUT} ({len(panel):,} rows, {len(panel.columns)} cols)")
    print(f"[M10] Sources: {sorted(panel['source'].unique())}")
    print(f"[M10] Schema types: {sorted(panel['schema_type'].unique())}")


if __name__ == "__main__":
    main()