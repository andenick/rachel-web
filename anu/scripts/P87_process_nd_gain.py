# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P87 -- Process ND-GAIN Country Index into tidy parquet.

Input:  data/raw/nd_gain/extracted/*.csv (from unzipped L87 download)
Output: data/processed/nd_gain_country_index.parquet

ND-GAIN CSV files cover vulnerability, readiness, and indicator scores
for 180+ countries, 2005-2024.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "ND_GAIN"
SERIES_ID = "nd_gain_index"


def _find_extracted_dir() -> Path:
    extracted = Path(__file__).resolve().parent.parent / "data" / "raw" / "nd_gain" / "extracted"
    if not extracted.exists() or not list(extracted.glob("*.csv")):
        raise FileNotFoundError(f"No ND-GAIN extracted CSVs in {extracted}; run L87 first.")
    return extracted


def _parse_nd_gain(extracted: Path) -> pd.DataFrame:
    """Load all ND-GAIN CSV files and build a combined country-year panel."""
    csvs = sorted(extracted.glob("*.csv"))
    print(f"[P87] found {len(csvs)} CSV files in extracted dir")
    frames = []
    for csv_path in csvs:
        try:
            df = pd.read_csv(csv_path, low_memory=False)
            df["source_file"] = csv_path.name
            frames.append(df)
            print(f"[P87]   {csv_path.name}: {len(df)} rows, {len(df.columns)} columns")
        except Exception as exc:
            print(f"[P87]   SKIP {csv_path.name}: {exc}")

    if not frames:
        raise RuntimeError("No CSV files parsed from ND-GAIN extraction")
    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined


def main() -> Path:
    extracted = _find_extracted_dir()
    df = _parse_nd_gain(extracted)
    print(f"[P87] combined {len(df):,} rows across {df['source_file'].nunique()} files")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P87] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[extracted],
        out_path=out_path,
        n_rows=len(df),
        notes="ND-GAIN Country Index (vulnerability + readiness); 180+ countries, 2005-2024",
    )
    return out_path


if __name__ == "__main__":
    main()