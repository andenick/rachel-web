# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P92 -- Process EEA Air Quality e-Reporting data into tidy parquet.

Input:  data/raw/eea_aq/eea_aq_<date>.csv
Output: data/processed/eea_aq.parquet

EEA Air Quality: station-level measurements across EU-27 + EEA countries.
Covers PM2.5, PM10, NO2, SO2, O3, CO, etc.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "EEA_AQ"
SERIES_ID = "eea_aq"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "eea_aq"
    candidates = sorted(raw_dir.glob("eea_aq_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No EEA AQ raw file in {raw_dir}; run L92 first.")
    return candidates[-1]


def _parse_eea_aq(path: Path) -> pd.DataFrame:
    """EEA AQ CSV: tabular station data with air quality measurements."""
    # Try multiple encodings
    for enc in ["utf-8", "latin-1", "cp1252"]:
        try:
            df = pd.read_csv(path, encoding=enc, low_memory=False)
            break
        except (UnicodeDecodeError, Exception):
            continue
    else:
        df = pd.read_csv(path, encoding="utf-8", encoding_errors="replace", low_memory=False)

    df.columns = [c.strip().lower().replace(" ", "_").replace("(", "").replace(")", "") for c in df.columns]
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P92] reading {raw_path.name}  ({raw_path.stat().st_size:,} bytes)")
    df = _parse_eea_aq(raw_path)
    print(f"[P92] parsed {len(df):,} rows, {len(df.columns)} columns")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P92] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="EEA Air Quality e-Reporting; EU-27 + EEA countries, validated data",
    )
    return out_path


if __name__ == "__main__":
    main()