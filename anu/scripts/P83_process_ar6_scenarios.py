# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P83 — Process IPCC AR6 Scenario Database into tidy scenario-variable parquet.

Input:  data/raw/ar6_scenarios/ar6_snapshot_<date>.csv (~500 MB)
Output: data/processed/ar6_scenarios.parquet

The AR6 Scenario Database CSV contains quantitative IAM pathways:
emissions, energy, land use, climate outcomes for hundreds of scenarios.
Key metadata columns identify model, scenario, region, variable, and unit.

This processor:
1. Reads the large CSV with chunked parsing
2. Standardizes column names
3. Writes parquet with snappy compression

Schema (key columns):
    Model, Scenario, Region, Variable, Unit,
    <year columns (2005-2100 in 5-year steps)>,
    + provenance stamps
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "AR6_SCENARIOS"
SERIES_ID = "ar6_scenarios"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ar6_scenarios"
    candidates = sorted(raw_dir.glob("ar6_snapshot_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No AR6 raw file in {raw_dir}; run L83 first.")
    return candidates[-1]


def _parse_ar6_csv(path: Path) -> pd.DataFrame:
    """Parse AR6 Scenario Database CSV with chunked reading for memory efficiency."""
    file_size_mb = path.stat().st_size / 1e6
    print(f"[P83] reading {file_size_mb:.0f} MB CSV...")

    # Use chunks for large file; aggregate metadata along the way
    chunks = []
    chunk_size = 100_000
    total_rows = 0

    # First pass: read just the header to understand structure
    header_df = pd.read_csv(path, nrows=0)
    n_cols = len(header_df.columns)
    print(f"[P83] header: {n_cols} columns")

    for i, chunk in enumerate(pd.read_csv(path, chunksize=chunk_size, low_memory=False)):
        chunks.append(chunk)
        total_rows += len(chunk)
        if (i + 1) % 10 == 0:
            print(f"[P83]   chunk {i+1}: {total_rows:,} rows so far...")

    df = pd.concat(chunks, ignore_index=True)
    del chunks  # free memory
    print(f"[P83] parsed {total_rows:,} rows x {n_cols} cols")

    # Identify key metadata columns
    meta_cols = [c for c in df.columns
                 if any(kw in str(c).lower()
                        for kw in ["model", "scenario", "region", "variable", "unit"])]
    year_cols = [c for c in df.columns if c not in meta_cols]
    print(f"[P83] meta cols: {len(meta_cols)}, year cols: {len(year_cols)} "
          f"(range: {min(year_cols) if year_cols else 'N/A'} -> {max(year_cols) if year_cols else 'N/A'})")
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    df = _parse_ar6_csv(raw_path)

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False, compression="snappy")
    out_size = out_path.stat().st_size / 1e6
    print(f"[P83] wrote {out_path}  ({len(df):,} rows, {out_size:.1f} MB parquet)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="IPCC AR6 Scenario Database (WGIII). Hundreds of IAM pathways. Zenodo snapshot v1.0.",
    )
    return out_path


if __name__ == "__main__":
    main()