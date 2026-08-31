# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P81 -- Process EPICA Dome C 800kyr CO2 into tidy parquet.

Input:  data/raw/epica_co2/edc-co2_<date>.txt
Output: data/processed/epica_co2.parquet

Schema:
    age_bp     : float64 (gas age, years BP)
    co2_ppmv   : float64 (CO2 concentration)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "EPICA_CO2"
SERIES_ID = "epica_co2"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "epica_co2"
    candidates = sorted(raw_dir.glob("edc-co2_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No EPICA CO2 raw file in {raw_dir}; run L81 first.")
    return candidates[-1]


def _parse_epica_co2(path: Path) -> pd.DataFrame:
    """EPICA Dome C CO2 TXT: old NOAA format (no # comments), space-delimited.
    Columns: Depth, Age (yr BP EDC1), CO2 (ppmv), sigma (ppmv)
    Also handles high-resolution + transition data sections.
    """
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        all_text = fh.read()

    # Strategy: find the numeric data lines.
    # The old NOAA format has header text, then a column header like
    # "Depth   Age   CO2   sigma" followed by space-delimited numbers.
    # We extract lines that look like data: start with digit or optional whitespace+digit.
    all_lines = all_text.splitlines()

    rows = []
    in_data = False
    for line in all_lines:
        stripped = line.strip()
        if not stripped:
            continue
        # Detect data start: line starts with digit (or whitespace + digit)
        if stripped[0].isdigit() or (len(stripped) > 1 and stripped[0] in ' -' and stripped[1].isdigit()):
            parts = stripped.split()
            if len(parts) >= 3:
                try:
                    # Check that at least 2 parts are numeric
                    float(parts[1])
                    float(parts[2])
                    rows.append(parts)
                    in_data = True
                except ValueError:
                    if in_data:
                        continue  # occasional non-numeric line in data section
        else:
            # If we were in data and hit non-numeric, we might still be in data
            # with a continuation line. Only reset in_data on a clear header line.
            pass

    if not rows:
        raise ValueError(f"No numeric data lines found in {path}")

    # First row with first column numeric is likely a data row, not a header
    # Filter to rows where cols 1 and 2 are numeric (Age, CO2)
    valid_rows = []
    for r in rows:
        if len(r) >= 3:
            try:
                age = float(r[1])
                co2 = float(r[2])
                valid_rows.append((age, co2))
            except ValueError:
                continue

    df = pd.DataFrame(valid_rows, columns=["age_bp", "co2_ppmv"])
    df = df.dropna(subset=["age_bp", "co2_ppmv"]).copy()
    df = df.sort_values("age_bp").reset_index(drop=True)
    return df[["age_bp", "co2_ppmv"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P81] reading {raw_path.name}")
    df = _parse_epica_co2(raw_path)
    print(f"[P81] parsed {len(df):,} rows "
          f"(age range: {df['age_bp'].min():.0f} -> {df['age_bp'].max():.0f} yr BP, "
          f"CO2: {df['co2_ppmv'].min():.1f} -> {df['co2_ppmv'].max():.1f} ppmv)")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P81] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="EPICA Dome C 800kyr CO2; gas age on EDC3 timescale",
    )
    return out_path


if __name__ == "__main__":
    main()