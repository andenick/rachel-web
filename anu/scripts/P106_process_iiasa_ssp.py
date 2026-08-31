# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P106 — Process IIASA SSP Database (DEFERRED — needs guest login).

Source: IIASA_SSP_DB — ssp.apps.ece.iiasa.ac.at
STATUS: Guest login available. XLSX download behind Scenario Explorer SPA.
        L82 saves portal page. Actual download needs Playwright.

This processor:
1. Checks if a manually-downloaded XLSX/CSV exists in the raw directory
2. If found: parses SSP data into tidy country-scenario-variable parquet
3. If not found: prints deferral note with instructions

SSP Database contents: population, GDP (PPP and MER), urbanization rate
for 5 SSP scenarios (SSP1-5), country-level, 2010-2100 (10-year steps).
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "IIASA_SSP_DB"
SERIES_ID = "iiasa_ssp"


def _find_data_file() -> Path | None:
    """Look for manually-downloaded SSP data file."""
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "iiasa_ssp"
    if not raw_dir.exists():
        return None
    for pattern in ["*.xlsx", "*.csv", "SSP*.xlsx", "SSP*.csv", "ssp_database*.xlsx"]:
        candidates = sorted(raw_dir.glob(pattern))
        # Filter out HTML and JSON note files
        candidates = [c for c in candidates if c.suffix in (".xlsx", ".csv")]
        if candidates:
            return candidates[-1]
    return None


def main() -> Path | None:
    data_path = _find_data_file()
    if data_path is None:
        print("[P106] DEFERRED — no XLSX/CSV found in data/raw/iiasa_ssp/")
        print("[P106] IIASA SSP Database requires guest login + browser download.")
        print("[P106] To obtain data:")
        print("[P106]   1. Navigate to https://ssp.apps.ece.iiasa.ac.at/")
        print("[P106]   2. Click 'Login as Guest'")
        print("[P106]   3. Download XLSX for desired SSP variables")
        print("[P106]   4. Save to data/raw/iiasa_ssp/")
        print("[P106]   5. Re-run P106")
        print("[P106] Variables: population, GDP (PPP and MER), urbanization rate")
        print("[P106] Scenarios: SSP1-5 baseline + policy variants")
        return None

    print(f"[P106] reading {data_path.name}")
    if data_path.suffix == ".xlsx":
        df = pd.read_excel(data_path, sheet_name=None)
        # Concatenate sheets if multiple
        if isinstance(df, dict):
            frames = []
            for sheet, sdf in df.items():
                sdf["sheet"] = sheet
                frames.append(sdf)
            df = pd.concat(frames, ignore_index=True)
        print(f"[P106] parsed {len(df):,} rows from SSP database")
    else:
        df = pd.read_csv(data_path)
        print(f"[P106] parsed {len(df):,} rows from SSP CSV")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P106] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[data_path],
        out_path=out_path,
        n_rows=len(df),
        notes="IIASA SSP Database — socioeconomic pathways: population, GDP, urbanization. Guest login.",
    )
    return out_path


if __name__ == "__main__":
    main()