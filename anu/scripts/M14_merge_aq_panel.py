# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M14 — Merge Study 14 Air Quality Panel.
OpenAQ station coverage snapshot.
Phase B note: AERONET raw data exists (37 MB in data/raw/aeronet/) but P53_process_aeronet.py
was not run (no processed parquet). Skipping until processor is executed.
Output: data/merged/STUDY_14_aq_panel.parquet
"""
from pathlib import Path
import pandas as pd
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_14_aq_panel.parquet"


def main():
    print("[M14] Building Air Quality panel...")
    path = PROCESSED / "openaq_coverage.parquet"
    if not path.exists():
        print("[M14] No processed data found")
        return

    df = pd.read_parquet(path)
    df["source"] = "openaq"
    print(f"  openaq_coverage {len(df):>6} rows x {len(df.columns)} cols")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    print(f"[M14] Wrote {OUT} ({len(df):,} rows)")


if __name__ == "__main__":
    main()