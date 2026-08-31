# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P109 -- Process Lancet Countdown indicators into tidy parquet.

Input:  data/raw/lancet_countdown/lancet_*_<date>.xlsx
Output: data/processed/lancet_countdown.parquet

Processes XLSX indicator files into long-format country-year panel.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "LANCET_COUNTDOWN"
SERIES_ID = "lancet_countdown"


def _find_raw_dir() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "lancet_countdown"
    if not raw_dir.exists():
        raise FileNotFoundError(f"No Lancet raw dir at {raw_dir}; run L88 first.")
    return raw_dir


def _parse_lancet(raw_dir: Path) -> pd.DataFrame:
    """Load each XLSX indicator file and combine."""
    xlsxs = sorted(raw_dir.glob("lancet_*.xlsx"))
    if not xlsxs:
        raise FileNotFoundError(f"No Lancet XLSX files in {raw_dir}")
    print(f"[P109] found {len(xlsxs)} XLSX files")
    frames = []
    for xlsx_path in xlsxs:
        try:
            indicator_key = xlsx_path.stem.split("_", 2)[1] if "_" in xlsx_path.stem else xlsx_path.stem
            df = pd.read_excel(xlsx_path, sheet_name=0)
            df["indicator"] = indicator_key
            df["source_file"] = xlsx_path.name
            frames.append(df)
            print(f"[P109]   {xlsx_path.name}: {len(df)} rows, {len(df.columns)} cols")
        except Exception as exc:
            print(f"[P109]   SKIP {xlsx_path.name}: {exc}")

    if not frames:
        raise RuntimeError("No Lancet XLSX files parsed")
    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined


def main() -> Path:
    raw_dir = _find_raw_dir()
    df = _parse_lancet(raw_dir)
    print(f"[P109] combined {len(df):,} rows across {df['indicator'].nunique()} indicators")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P109] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_dir],
        out_path=out_path,
        n_rows=len(df),
        notes="Lancet Countdown on Health and Climate Change (2025 report indicators)",
    )
    return out_path


if __name__ == "__main__":
    main()