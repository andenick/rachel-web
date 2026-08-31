# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P85 -- Process Temperature-12k Holocene stack into tidy parquet.

Input:  data/raw/temp12k/temp12k_stack_<date>.csv
Output: data/processed/temp12k_stack.parquet

Kaufman et al. 2020 global Holocene temperature reconstruction.
Columns: age (yr BP), temperature anomaly (deg C vs 1800-1900 baseline), plus CI bounds.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "TEMP12K"
SERIES_ID = "temp12k_stack"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "temp12k"
    candidates = sorted(raw_dir.glob("temp12k_stack_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No Temp12k raw file in {raw_dir}; run L85 first.")
    return candidates[-1]


def _parse_temp12k(path: Path) -> pd.DataFrame:
    """Temp12k CSV: the global temperature stack columns.
    Expected: 'age_calBP' or 'Year_BP', temperature anomaly columns, 2.5%/97.5% CI columns.
    """
    df = pd.read_csv(path, comment="#", low_memory=False)
    df.columns = [c.strip().lower().replace(" ", "_").replace("(", "").replace(")", "") for c in df.columns]

    # Detect columns
    age_col = next((c for c in df.columns if "age" in c or "year" in c), df.columns[0])
    temp_col = next((c for c in df.columns if "temp" in c or "anomaly" in c), df.columns[1] if len(df.columns) > 1 else None)

    out = pd.DataFrame()
    out["age_yr_bp"] = pd.to_numeric(df[age_col], errors="coerce")
    if temp_col:
        out["temp_anomaly_c"] = pd.to_numeric(df[temp_col], errors="coerce")

    # Optionally pick up CI columns
    for ci_col in ["2.5%", "97.5%", "ci_low", "ci_high", "sd"]:
        match = next((c for c in df.columns if ci_col in c), None)
        if match:
            out[match] = pd.to_numeric(df[match], errors="coerce")

    out = out.dropna(subset=["age_yr_bp"]).sort_values("age_yr_bp").reset_index(drop=True)
    return out


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P85] reading {raw_path.name}")
    df = _parse_temp12k(raw_path)
    print(f"[P85] parsed {len(df):,} rows, columns: {list(df.columns)}")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P85] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Kaufman et al. 2020 Temperature-12k Holocene reconstruction",
    )
    return out_path


if __name__ == "__main__":
    main()