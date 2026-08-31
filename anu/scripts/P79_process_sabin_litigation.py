# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P79 — Process Sabin Climate Litigation data (DEFERRED — needs browser CSV).

Source: SABIN_LITIGATION — climatecasechart.com
STATUS: CSV download is JS-triggered (Next.js). Server always returns HTML.
        L79 saves HTML page. Actual CSV extraction needs Playwright.

This processor:
1. Checks if a manually-downloaded CSV exists in the raw directory
2. If found: parses and outputs tidy litigation parquet
3. If not found: prints deferral note with instructions
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "SABIN_LITIGATION"
SERIES_ID = "sabin_litigation"


def _find_csv() -> Path | None:
    """Look for manually-downloaded CSV in raw/sabin_litigation/."""
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "sabin_litigation"
    if not raw_dir.exists():
        return None
    for pattern in ["*.csv", "climate_casechart*.csv", "sabin*.csv", "cases*.csv"]:
        candidates = sorted(raw_dir.glob(pattern))
        if candidates:
            return candidates[-1]
    return None


def main() -> Path | None:
    csv_path = _find_csv()
    if csv_path is None:
        print("[P79] DEFERRED — no CSV found in data/raw/sabin_litigation/")
        print("[P79] Sabin Climate Litigation CSV requires browser download (Next.js SPA).")
        print("[P79] To obtain CSV:")
        print("[P79]   1. Navigate to https://www.climatecasechart.com/search?cfn=target")
        print("[P79]   2. Click the CSV download button")
        print("[P79]   3. Save the CSV to data/raw/sabin_litigation/")
        print("[P79]   4. Re-run P79")
        print("[P79] Database: 3,000+ cases, 15,000+ documents, unified US + global.")
        return None

    print(f"[P79] reading {csv_path.name}")
    df = pd.read_csv(csv_path, low_memory=False)
    print(f"[P79] parsed {len(df):,} litigation cases ({len(df.columns)} columns)")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P79] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[csv_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Sabin Center Climate Litigation Database. Unified US + global climate caselaw (Sept 2025 relaunch).",
    )
    return out_path


if __name__ == "__main__":
    main()