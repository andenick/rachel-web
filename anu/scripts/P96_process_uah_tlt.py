# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P96 -- Process UAH TLT v6.1 fixed-width TXT into tidy monthly anomaly parquet.

Input:  data/raw/uah_tlt/uahncdc_lt_6.1_<date>.txt
Output: data/processed/uah_tlt_monthly.parquet

Native baseline: 1991-2020 (UAH's standard reference period for v6.1)
Units: degrees Celsius anomaly

Raw file format (fixed-width; header lines then data):
    Year  Mo   Globe   Land   Ocean     NH     SH  Trpcs  NoExt  SoExt  NoPol  SoPol  USA48  USA49  AUST
    ...
    1978  12   -0.34   ...  (values are in degrees C to 2 decimal places)
    ...
    Missing values: -99.99 (or -999.99 in some versions)

Schema:
    date             : datetime64[ns, UTC]  (month start)
    year             : int
    month            : int (1-12)
    anomaly_c_globe  : float (native UAH baseline, deg C)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "UAH_TLT"
SERIES_ID = "uah_tlt_monthly"
MISSING_SENTINELS = {-99.99, -999.99, -99.0, -999.0}


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "uah_tlt"
    candidates = sorted(raw_dir.glob("uahncdc_lt_6.1_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No UAH TLT raw file in {raw_dir}; run L41 first.")
    return candidates[-1]


def _parse_uah_txt(path: Path) -> pd.DataFrame:
    """Parse UAH v6.1 fixed-width TXT.

    Header lines (starting with 'Year' or decimal years like '1978.0') are skipped.
    Data lines have fixed-width columns: Year(4), Mo(4), Globe(6), etc.
    """
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    # Find the data start: second line containing 'Year' or first numeric-only line
    data_lines: list[str] = []
    in_data = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        # Detect header lines to skip
        if stripped.startswith("Year") or stripped.startswith("YEAR"):
            continue
        # Try to parse as a data line: first token should be an integer year
        tokens = stripped.split()
        if not tokens:
            continue
        try:
            int(tokens[0])
        except ValueError:
            # Not a data line (comment, header, etc.)
            continue
        if len(tokens) >= 4:
            data_lines.append(stripped)

    if not data_lines:
        raise ValueError("No data lines found in UAH file.")

    rows: list[dict] = []
    for line in data_lines:
        tokens = line.split()
        if len(tokens) < 3:
            continue
        try:
            yr = int(tokens[0])
            mo = int(tokens[1])
            globe = float(tokens[2])
        except (ValueError, IndexError):
            continue
        if globe in MISSING_SENTINELS:
            globe = None
        rows.append({"year": yr, "month": mo, "anomaly_c_native": globe})

    df = pd.DataFrame(rows)
    df = df.dropna(subset=["anomaly_c_native"]).copy()
    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)

    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P96] reading {raw_path.name}")
    df = _parse_uah_txt(raw_path)
    print(f"[P96] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P96] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="UAH TLT v6.1 global mean, native 1991-2020 baseline (deg C). Satellite MSU/AMSU lower troposphere record.",
    )
    return out_path


if __name__ == "__main__":
    main()