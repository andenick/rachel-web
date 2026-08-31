# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P89 -- Process Yale Climate Opinion Maps (YCOM) into tidy parquet.

Input:  data/raw/ypccc_opinion/ycom_county_<date>.csv
Output: data/processed/ypccc_opinion.parquet

US county-level climate opinion data from YPCCC/YCOM.
Columns include county FIPS, state, various opinion percentages.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "YPCCC_OPINION"
SERIES_ID = "ypccc_opinion"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ypccc_opinion"
    candidates = sorted(raw_dir.glob("ycom_county_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No YCOM raw file in {raw_dir}; run L89 first.")
    return candidates[-1]


def _parse_ycom(path: Path) -> pd.DataFrame:
    """YCOM CSV: county-level climate opinion data.
    First row may be metadata, data starts after a 'GeoType' row.
    """
    # Peek at file to find data start; try multiple encodings
    enc = "utf-8"
    try:
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
    except UnicodeDecodeError:
        enc = "latin-1"
        with open(path, "r", encoding="latin-1") as fh:
            lines = fh.readlines()

    # Find the row that starts with "GeoType" which is typically the header
    skip = 0
    for i, line in enumerate(lines):
        if line.strip().startswith("GeoType") or line.strip().startswith("geo"):
            skip = i
            break

    df = pd.read_csv(path, skiprows=skip, low_memory=False, encoding=enc)
    df.columns = [c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P89] reading {raw_path.name}")
    df = _parse_ycom(raw_path)
    print(f"[P89] parsed {len(df):,} rows, {len(df.columns)} columns")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P89] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Yale Climate Opinion Maps; US county-level, MRP model estimates",
    )
    return out_path


if __name__ == "__main__":
    main()