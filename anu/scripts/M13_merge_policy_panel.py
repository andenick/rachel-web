# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M13 — Merge Study 13 Climate Policy + Pledges Panel.
Stacked long format: each source table preserved with source provenance.
Output: data/merged/STUDY_13_policy_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_13_policy_panel.parquet"


def load_table(filename, source_label):
    """Load, add source column, return or None."""
    path = PROCESSED / filename
    if not path.exists():
        print(f"  {source_label:<20} SKIP (missing)")
        return None
    df = pd.read_parquet(path)
    if df.empty:
        print(f"  {source_label:<20} 0 rows (empty)")
        return None
    df["source"] = source_label
    # If no date column, add a processed_at marker
    if "date" not in df.columns and "year" not in df.columns:
        # Some have submission_date or similar
        pass
    print(f"  {source_label:<20} {len(df):>6} rows x {len(df.columns)} cols")
    return df


def main():
    print("[M13] Building Policy panel...")
    sources = [
        ("ndc_registry.parquet", "ndc_registry"),
        ("net_zero_tracker.parquet", "net_zero_tracker"),
        ("icap_ets.parquet", "icap_ets"),
        ("imf_subsidies.parquet", "imf_subsidies"),
        ("sabin_litigation.parquet", "sabin_litigation"),
        ("cat_tracker.parquet", "cat_tracker"),
    ]

    frames = []
    for fname, label in sources:
        df = load_table(fname, label)
        if df is not None:
            frames.append(df)

    if not frames:
        print("[M13] No data")
        return

    # Stack - keep all source-specific columns
    panel = pd.concat(frames, ignore_index=True, sort=False)

    # Ensure date columns are datetime where applicable
    for dc in ["date", "submission_date", "start_date", "end_date", "last_updated"]:
        if dc in panel.columns:
            try:
                panel[dc] = pd.to_datetime(panel[dc], errors="coerce")
            except Exception:
                pass

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M13] Wrote {OUT} ({len(panel):,} rows, {len(panel.columns)} cols)")
    sources_used = sorted(panel["source"].unique())
    print(f"[M13] Sources: {sources_used}")


if __name__ == "__main__":
    main()