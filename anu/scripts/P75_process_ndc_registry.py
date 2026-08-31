# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P75 — Process UNFCCC NDC Registry into tidy country-NDC parquet.

Input:  data/raw/ndc_registry/ndcs_<date>.csv
Output: data/processed/ndc_registry.parquet

Schema:
    party_iso         : str (3-letter ISO code)
    party_name        : str
    title             : str (NDC document title)
    file_type         : str (NDC, updated_NDC, etc.)
    language          : str
    version           : str
    status            : str
    submission_date   : datetime64[ns]
    document_url      : str (encodedAbsUrl)
    original_filename : str
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "NDC_REGISTRY"
SERIES_ID = "ndc_registry"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ndc_registry"
    candidates = sorted(raw_dir.glob("ndcs_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No NDC raw file in {raw_dir}; run L75 first.")
    return candidates[-1]


def _parse_ndc_csv(path: Path) -> pd.DataFrame:
    """Parse openclimatedata NDC CSV into tidy DataFrame."""
    df = pd.read_csv(path)
    # Rename columns to snake_case
    col_map = {
        "code": "party_iso",
        "party": "party_name",
        "title": "title",
        "fileType": "file_type",
        "language": "language",
        "version": "version",
        "status": "status",
        "submissionDate": "submission_date",
        "encodedAbsUrl": "document_url",
        "originalFilename": "original_filename",
    }
    df = df.rename(columns=col_map)
    # Keep only mapped columns
    keep = list(col_map.values())
    df = df[[c for c in keep if c in df.columns]]
    # Parse dates
    df["submission_date"] = pd.to_datetime(df["submission_date"], errors="coerce")
    # Drop rows with no party_iso
    df = df.dropna(subset=["party_iso"]).copy()
    df = df.sort_values(["party_iso", "submission_date"]).reset_index(drop=True)
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P75] reading {raw_path.name}")
    df = _parse_ndc_csv(raw_path)
    print(f"[P75] parsed {len(df):,} NDC submissions "
          f"for {df['party_iso'].nunique()} countries "
          f"(range: {df['submission_date'].min().date()} -> {df['submission_date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P75] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="UNFCCC NDC Registry via openclimatedata GitHub mirror",
    )
    return out_path


if __name__ == "__main__":
    main()