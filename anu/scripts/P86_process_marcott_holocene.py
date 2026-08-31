# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P86 -- Process Marcott et al. 2013 Holocene global temperature reconstruction.

Input:  data/raw/marcott_holocene/marcott2013_<date>.txt
Output: data/processed/marcott_holocene.parquet

Schema:
    age_yr_bp          : float64  (age in years BP)
    temp_anomaly_c     : float64  (temperature anomaly vs 1961-1990)
    plus variants for CI and local stacks if available
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "MARCOTT_HOLOCENE"
SERIES_ID = "marcott_holocene"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "marcott_holocene"
    candidates = sorted(raw_dir.glob("marcott2013_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No Marcott raw file in {raw_dir}; run L86 first.")
    return candidates[-1]


def _parse_marcott(path: Path) -> pd.DataFrame:
    """Marcott 2013 TXT: comment header, then tab/space-delimited.
    Columns typically: age (yr BP), temperature anomaly, 1-sigma CI, etc.
    """
    df = pd.read_csv(path, comment="#", sep=r"\s+", engine="python")
    ncol = len(df.columns)
    if ncol >= 2:
        col_names = ["age_yr_bp", "temp_anomaly_c"]
        if ncol >= 3:
            col_names.append("ci_1sigma")
        if ncol >= 4:
            col_names.extend([f"col_{i}" for i in range(3, ncol)])
        df.columns = col_names
    for c in df.columns:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["age_yr_bp", "temp_anomaly_c"]).sort_values("age_yr_bp").reset_index(drop=True)
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P86] reading {raw_path.name}")
    df = _parse_marcott(raw_path)
    print(f"[P86] parsed {len(df):,} rows "
          f"(age range: {df['age_yr_bp'].min():.0f} -> {df['age_yr_bp'].max():.0f} yr BP, "
          f"temp: {df['temp_anomaly_c'].min():.2f} -> {df['temp_anomaly_c'].max():.2f} C)")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P86] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Marcott et al. 2013 Holocene temperature stack",
    )
    return out_path


if __name__ == "__main__":
    main()