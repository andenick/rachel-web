# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P57 -- Process GLEAM evapotranspiration access note into registry.

Input:  data/raw/gleam/gleam_access_note.parquet
Output: data/processed/gleam_access.parquet

NOTE: GLEAM full download requires either (a) Zenodo file enumeration
or (b) SFTP registration at gleam.eu. This processor records the access
status. Once full download is automated, replace with full processing.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "GLEAM"
SERIES_ID = "gleam_access"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gleam"
    candidates = sorted(raw_dir.glob("gleam_access_note.parquet"))
    if not candidates:
        raise FileNotFoundError(f"No GLEAM access note in {raw_dir}; run L57 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P57] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P57] wrote access record to {out_path}")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="GLEAM v4.2a access note. Full download requires Zenodo file "
              "enumeration or SFTP registration at gleam.eu (port 2225). "
              "Components: Et, Eb, Ei, Es, Et_canopy. 0.1deg daily, 1980-present.",
    )
    return out_path


if __name__ == "__main__":
    main()