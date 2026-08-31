# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P91 -- Process FAOSTAT bulk data into tidy parquet.

Input:  data/raw/faostat/faostat_*_<date>.zip
Output: data/processed/faostat_*.parquet

Processes FAOSTAT bulk ZIP archives (Emissions, Land Use, Food Security).
Extracts key CSV files and normalizes into long-format panels.
"""

from __future__ import annotations
import sys
import zipfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "FAOSTAT"
SERIES_ID = "faostat"


def _find_raw_dir() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "faostat"
    if not raw_dir.exists() or not list(raw_dir.glob("faostat_*.zip")):
        raise FileNotFoundError(f"No FAOSTAT raw files in {raw_dir}; run L91 first.")
    return raw_dir


def _parse_faostat(raw_dir: Path) -> pd.DataFrame:
    """Extract ZIP archives, find the main CSV, and combine."""
    zips = sorted(raw_dir.glob("faostat_*.zip"))
    frames = []
    for zip_path in zips:
        key = zip_path.stem.replace("_2026", "").rsplit("_", 1)[0]  # Extract domain key
        print(f"[P91] processing {zip_path.name}  (key={key})")
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
                if not csvs:
                    print(f"[P91]   no CSV found in {zip_path.name}")
                    continue
                # Use the largest CSV as the main data file
                main_csv = max(csvs, key=lambda n: zf.getinfo(n).file_size)
                print(f"[P91]   extracting {main_csv} ({zf.getinfo(main_csv).file_size:,} bytes)")
                zf.extract(main_csv, raw_dir / "extracted")
                df = pd.read_csv(raw_dir / "extracted" / main_csv, low_memory=False)
                df["source_key"] = key
                df["source_file"] = main_csv
                frames.append(df)
        except Exception as exc:
            print(f"[P91]   SKIP {zip_path.name}: {exc}")

    if not frames:
        raise RuntimeError("No FAOSTAT CSVs parsed")
    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined


def main() -> Path:
    raw_dir = _find_raw_dir()
    df = _parse_faostat(raw_dir)
    print(f"[P91] combined {len(df):,} rows across {df['source_key'].nunique()} domains")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P91] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_dir],
        out_path=out_path,
        n_rows=len(df),
        notes="FAOSTAT bulk data: food security, emissions, land use",
    )
    return out_path


if __name__ == "__main__":
    main()