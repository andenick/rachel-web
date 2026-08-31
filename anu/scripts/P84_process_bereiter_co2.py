# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P84 -- Process Bereiter et al. 2015 Antarctic CO2 composite into tidy parquet.

Input:  data/raw/bereiter_co2/bereiter_co2_<date>.txt
Output: data/processed/bereiter_co2.parquet

NOAA Template v4.0: # comment header, tab-delimited columns.
Multi-core Antarctic composite: EPICA Dome C, Vostok, Law Dome, WAIS, etc.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "BEREITER_CO2"
SERIES_ID = "bereiter_co2"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "bereiter_co2"
    candidates = sorted(raw_dir.glob("bereiter_co2_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No Bereiter CO2 raw file in {raw_dir}; run L84 first.")
    return candidates[-1]


def _parse_bereiter(path: Path) -> pd.DataFrame:
    """NOAA Template v4.0: # comments, tab-delimited.
    Columns include: Age (yr BP), CO2 (ppmv), and per-core columns.
    """
    df = pd.read_csv(path, comment="#", sep="\t", engine="python")
    df.columns = [c.strip() for c in df.columns]
    # Find age and CO2 columns
    age_col = next((c for c in df.columns if "age" in c.lower() or "time" in c.lower()), df.columns[0])
    co2_col = next((c for c in df.columns if "co2" in c.lower()), df.columns[1] if len(df.columns) > 1 else None)

    out = pd.DataFrame()
    out["age_bp"] = pd.to_numeric(df[age_col], errors="coerce")
    if co2_col:
        out["co2_ppmv"] = pd.to_numeric(df[co2_col], errors="coerce")
    out = out.dropna(subset=["age_bp", "co2_ppmv"]).sort_values("age_bp").reset_index(drop=True)
    return out


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P84] reading {raw_path.name}")
    df = _parse_bereiter(raw_path)
    print(f"[P84] parsed {len(df):,} rows "
          f"(age range: {df['age_bp'].min():.0f} -> {df['age_bp'].max():.0f} yr BP, "
          f"CO2: {df['co2_ppmv'].min():.1f} -> {df['co2_ppmv'].max():.1f} ppmv)")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P84] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Bereiter et al. 2015 Antarctic CO2 composite (800 kyr)",
    )
    return out_path


if __name__ == "__main__":
    main()