# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P107 -- Process LR04 benthic d18O stack into tidy parquet.

Input:  data/raw/lr04_benthic/lr04_d18o_<date>.txt
Output: data/processed/lr04_benthic.parquet

Schema:
    age_ka          : float64  (age in kyr)
    d18o_per_mil    : float64  (benthic delta-18O)
    std_error       : float64  (standard error)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "LR04_BENTHIC"
SERIES_ID = "lr04_benthic"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "lr04_benthic"
    candidates = sorted(raw_dir.glob("lr04_d18o_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No LR04 raw file in {raw_dir}; run L83 first.")
    return candidates[-1]


def _parse_lr04(path: Path) -> pd.DataFrame:
    """LR04 TXT: # comment header, tab-delimited.
    Columns: Time (ka), Benthic d18O (per mil), Standard error
    """
    df = pd.read_csv(path, comment="#", sep=r"\s+", engine="python")
    col_names = ["age_ka", "d18o_per_mil", "std_error"]
    if len(df.columns) >= 3:
        df.columns = col_names[: len(df.columns)]
    else:
        df.columns = col_names[: len(df.columns)]
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["age_ka", "d18o_per_mil"]).sort_values("age_ka").reset_index(drop=True)
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P107] reading {raw_path.name}")
    df = _parse_lr04(raw_path)
    print(f"[P107] parsed {len(df):,} rows "
          f"(age range: {df['age_ka'].min():.0f} -> {df['age_ka'].max():.0f} kyr, "
          f"d18O: {df['d18o_per_mil'].min():.2f} -> {df['d18o_per_mil'].max():.2f})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P107] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="LR04 benthic d18O stack, 5.3 Myr, Lisiecki & Raymo 2005",
    )
    return out_path


if __name__ == "__main__":
    main()