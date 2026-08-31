# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P110 -- Process IDMC Internal Displacement data into tidy parquet.

Input:  data/raw/idmc_displacement/idmc_displacement_<date>.xlsx
Output: data/processed/idmc_displacement.parquet

IDMC GIDD: Global Internal Displacement Database.
Conflict and disaster-induced displacement, 2008-present.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "IDMC_DISPLACEMENT"
SERIES_ID = "idmc_displacement"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "idmc_displacement"
    candidates = sorted(raw_dir.glob("idmc_displacement_*.xlsx"))
    if not candidates:
        raise FileNotFoundError(f"No IDMC raw file in {raw_dir}; run L90 first.")
    return candidates[-1]


def _parse_idmc(path: Path) -> pd.DataFrame:
    """IDMC Excel: multi-sheet workbook with displacement data."""
    xl = pd.ExcelFile(path)
    print(f"[P110] sheets: {xl.sheet_names}")
    frames = []
    for sheet in xl.sheet_names:
        try:
            df = xl.parse(sheet)
            if df.empty:
                continue
            df["sheet_name"] = sheet
            frames.append(df)
            print(f"[P110]   {sheet}: {len(df)} rows, {len(df.columns)} cols")
        except Exception as exc:
            print(f"[P110]   SKIP sheet {sheet}: {exc}")
    if not frames:
        raise RuntimeError(f"No data parsed from IDMC XLSX: {path}")
    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P110] reading {raw_path.name}")
    df = _parse_idmc(raw_path)
    print(f"[P110] combined {len(df):,} rows")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P110] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="IDMC Global Internal Displacement Database (GIDD)",
    )
    return out_path


if __name__ == "__main__":
    main()