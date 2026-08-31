# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P82 -- Process EPICA Dome C deuterium/temperature into tidy parquet.

Input:  data/raw/epica_temp/edc_temp_<date>.txt
Output: data/processed/epica_temp.parquet

NOAA Template format: # comments, then tab-delimited columns.
    Age (yr BP EDC3), Deuterium (per mil), Temperature (deg C vs present)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "EPICA_TEMP"
SERIES_ID = "epica_temp"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "epica_temp"
    candidates = sorted(raw_dir.glob("edc_temp_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No EPICA Temp raw file in {raw_dir}; run L82 first.")
    return candidates[-1]


def _parse_epica_temp(path: Path) -> pd.DataFrame:
    """NOAA Template TXT: # comment header, then tab-delimited data.
    Columns: Bag, depth_top_m, age_calBP, Deuterium, Temperature
    """
    df = pd.read_csv(path, comment="#", sep="\t", engine="python")
    df.columns = [c.strip() for c in df.columns]
    print(f"[P82] raw columns: {list(df.columns)}")
    print(f"[P82] raw shape: {df.shape}")
    
    # Detect columns by name (not position)
    age_col = None
    deuterium_col = None
    temp_col = None
    for c in df.columns:
        cl = c.lower()
        if 'age' in cl and age_col is None:
            age_col = c
        elif 'deuterium' in cl and deuterium_col is None:
            deuterium_col = c
        elif 'temperature' in cl or 'temp' in cl:
            if temp_col is None:
                temp_col = c
    
    if age_col is None:
        # Fallback: first numeric column
        age_col = df.columns[2] if len(df.columns) > 2 else df.columns[0]
    if deuterium_col is None:
        deuterium_col = df.columns[3] if len(df.columns) > 3 else None
    if temp_col is None:
        temp_col = df.columns[4] if len(df.columns) > 4 else None

    print(f"[P82] detected: age_col={age_col}, deuterium_col={deuterium_col}, temp_col={temp_col}")
    
    out = pd.DataFrame()
    out["age_bp"] = pd.to_numeric(df[age_col], errors="coerce")
    if deuterium_col:
        out["deuterium_per_mil"] = pd.to_numeric(df[deuterium_col], errors="coerce")
    if temp_col:
        out["temp_c"] = pd.to_numeric(df[temp_col], errors="coerce")
    out = out.dropna(subset=["age_bp"]).sort_values("age_bp").reset_index(drop=True)
    return out


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P82] reading {raw_path.name}")
    df = _parse_epica_temp(raw_path)
    cols = list(df.columns)
    print(f"[P82] parsed {len(df):,} rows "
          f"(age range: {df['age_bp'].min():.0f} -> {df['age_bp'].max():.0f} yr BP, "
          f"columns: {cols})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P82] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="EPICA Dome C 800kyr deuterium and temperature on EDC3 timescale",
    )
    return out_path


if __name__ == "__main__":
    main()