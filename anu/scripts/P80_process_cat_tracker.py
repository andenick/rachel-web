# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P80 — Climate Action Tracker processing (DEFERRED — portal-only).

Source: CAT_TRACKER — climateactiontracker.org
STATUS: Full portal-only. Data Explorer is JS SPA with per-country CSV downloads.
        No bulk API, no server-side CSV endpoint. L80 saves HTML pages.

This processor:
1. Checks if manually-downloaded per-country CSVs exist
2. If found: concatenates and outputs combined parquet
3. If not found: prints deferral note with country list and instructions

CAT covers 40+ countries + EU with: historical emissions, targets/pledges,
policy projections, and Fair Share data vs 1.5C benchmarks.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "CAT_TRACKER"
SERIES_ID = "cat_tracker"


def _find_csvs() -> list[Path]:
    """Look for manually-downloaded CAT CSVs in raw/cat_tracker/."""
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "cat_tracker"
    if not raw_dir.exists():
        return []
    # CAT downloads are per-country; find all CSVs (not HTML)
    csvs = [p for p in sorted(raw_dir.glob("*.csv"))
            if p.stat().st_size > 1000]  # filter out empty files
    return csvs


def main() -> Path | None:
    csv_paths = _find_csvs()
    if not csv_paths:
        print("[P80] DEFERRED — no CSVs found in data/raw/cat_tracker/")
        print("[P80] CAT Data Explorer is FULL PORTAL-ONLY (JS SPA).")
        print("[P80] Per-country CSV downloads from https://climateactiontracker.org/cat-data-explorer/")
        print("[P80] Countries covered: 40+ including AR, AU, BR, CA, CN, EU, IN, ID, JP, MX,")
        print("[P80]   RU, SA, ZA, KR, TR, UK, US, and many more.")
        print("[P80] To obtain CSVs:")
        print("[P80]   1. Use Playwright to iterate countries at /cat-data-explorer/")
        print("[P80]   2. Click 'Download scenario data' per country")
        print("[P80]   3. Save each CSV to data/raw/cat_tracker/")
        print("[P80]   4. Re-run P80")
        return None

    print(f"[P80] found {len(csv_paths)} per-country CSVs")
    frames = []
    for p in csv_paths:
        try:
            df = pd.read_csv(p, low_memory=False)
            # Extract country name from filename
            country = p.stem.split("_")[0] if "_" in p.stem else p.stem
            df["country"] = country
            frames.append(df)
            print(f"[P80]   {p.name}: {len(df)} rows x {len(df.columns)} cols")
        except Exception as e:
            print(f"[P80]   SKIP {p.name}: {e}")

    if not frames:
        print("[P80] no valid CSVs could be parsed")
        return None

    df = pd.concat(frames, ignore_index=True)
    print(f"[P80] combined {len(df):,} rows across {len(csv_paths)} countries")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P80] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=csv_paths,
        out_path=out_path,
        n_rows=len(df),
        notes="Climate Action Tracker — per-country scenario data. 40+ countries. Manual browser download.",
    )
    return out_path


if __name__ == "__main__":
    main()