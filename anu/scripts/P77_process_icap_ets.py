# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P77 — Process ICAP ETS data (DEFERRED — needs browser CSV extraction).

Source: ICAP_ETS — icapcarbonaction.com/en/ets
STATUS: CSV download is JS-triggered (Drupal). Server always returns HTML.
        L77 saves HTML page. Actual CSV extraction needs Playwright.

This processor:
1. Checks if a manually-downloaded CSV exists in the raw directory
2. If found: parses and outputs tidy ETS parquet
3. If not found: prints deferral note with instructions
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "ICAP_ETS"
SERIES_ID = "icap_ets"


def _find_csv() -> Path | None:
    """Look for manually-downloaded CSV in raw/icap_ets/."""
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "icap_ets"
    if not raw_dir.exists():
        return None
    # First check for actual CSVs
    for pattern in ["*.csv", "ICAP*.csv", "ETS*.csv"]:
        candidates = sorted(raw_dir.glob(pattern))
        if candidates:
            return candidates[-1]
    return None


def main() -> Path | None:
    csv_path = _find_csv()
    if csv_path is None:
        print("[P77] DEFERRED — no CSV found in data/raw/icap_ets/")
        print("[P77] ICAP ETS CSV export requires a browser (Drupal JS).")
        print("[P77] To obtain CSV:")
        print("[P77]   1. Navigate to https://icapcarbonaction.com/en/ets")
        print("[P77]   2. Click the CSV download button")
        print("[P77]   3. Save the CSV to data/raw/icap_ets/")
        print("[P77]   4. Re-run P77")
        return None

    print(f"[P77] reading {csv_path.name}")
    df = pd.read_csv(csv_path)
    print(f"[P77] parsed {len(df):,} ETS records ({len(df.columns)} columns)")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P77] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[csv_path],
        out_path=out_path,
        n_rows=len(df),
        notes="ICAP ETS Map data (manually downloaded via browser). 38 operational + 20 developing ETSs.",
    )
    return out_path


if __name__ == "__main__":
    main()