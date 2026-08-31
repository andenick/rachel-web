# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M03 — Merge Study 03 Sea Level Panel.
NASA GMSL altimetry record.
Output: data/merged/STUDY_03_sea_level_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_03_sea_level_panel.parquet"


def main():
    print("[M03] Building Sea Level panel...")
    path = PROCESSED / "nasa_gmsl.parquet"
    if not path.exists():
        print("[M03] No processed data found")
        return

    df = pd.read_parquet(path)
    df["source"] = "nasa_gmsl"
    print(f"  nasa_gmsl       {len(df):>6} rows x {len(df.columns)} cols")

    # Reorder: date columns first
    date_cols = ["date", "year", "decimal_year"]
    present_date_cols = [c for c in date_cols if c in df.columns]
    other_cols = [c for c in df.columns if c not in present_date_cols]
    df = df[present_date_cols + other_cols]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    print(f"[M03] Wrote {OUT} ({len(df):,} rows)")
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        print(f"[M03] Date range: {df['date'].min()} to {df['date'].max()}")


if __name__ == "__main__":
    main()