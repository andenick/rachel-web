# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P42 -- Process RSS TLT v4.0 space-delimited TXT into tidy monthly anomaly parquet.

Input:  data/raw/rss_tlt/RSS_TLT_v04_0_<date>.txt
Output: data/processed/rss_tlt_monthly.parquet

Native baseline: 1979-1998 (RSS's standard reference period)
Units: degrees Celsius anomaly

Raw file format (space-delimited, header rows then data):
    ...
    Year  Mo   TLT Land  TLT Ocean  TLT Land+Ocean  ...
    ...
    1979   1    -0.121    -0.067    -0.088    ...
    ...

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    anomaly_c_native     : float (native RSS baseline, deg C, Land+Ocean)
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "RSS_TLT"
SERIES_ID = "rss_tlt_monthly"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "rss_tlt"
    candidates = sorted(raw_dir.glob("RSS_TLT_v04_0_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No RSS TLT raw file in {raw_dir}; run L42 first.")
    return candidates[-1]


def _parse_rss_txt(path: Path) -> pd.DataFrame:
    """Parse RSS v4.0 space-delimited TXT. Extract Land+Ocean global mean.

    File has header rows with descriptive text; data starts at a line with
    integer year/month values and ~8+ columns.
    """
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    # Find the header line with column names
    col_indices: list[int] = []
    data_lines: list[str] = []
    header_found = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        tokens = stripped.split()
        # Detect the column header row
        if "Year" in tokens and "Mo" in tokens and not header_found:
            # Find the Land+Ocean column index
            for i, t in enumerate(tokens):
                if "Land" in t and "Ocean" in t and "+" in stripped:
                    col_indices = [0, 1, i]  # year, month, land+ocean
                    header_found = True
            continue
        # Once header found, data starts
        if header_found and len(tokens) >= 3:
            data_lines.append(tokens)

    if not col_indices:
        # Fallback: assume columns 0=Year, 1=Mo, 5 or 6=Land+Ocean
        col_idx = 6 if data_lines and len(data_lines[0]) >= 7 else 5
        col_indices = [0, 1, col_idx]
        data_lines = []
        # Re-scan with fallback indices
        for line in lines:
            stripped = line.strip()
            tokens = stripped.split()
            if not tokens:
                continue
            try:
                yr = int(tokens[0])
                mo = int(tokens[1])
                if 1 <= mo <= 12 and len(tokens) >= max(col_indices) + 1:
                    data_lines.append(tokens)
            except (ValueError, IndexError):
                continue

    rows: list[dict] = []
    for tokens in data_lines:
        try:
            yr = int(tokens[col_indices[0]])
            mo = int(tokens[col_indices[1]])
            val = float(tokens[col_indices[2]])
            if abs(val) < 1e-6:
                val = 0.0
            rows.append({"year": yr, "month": mo, "anomaly_c_native": float(val)})
        except (ValueError, IndexError):
            continue

    if not rows:
        raise ValueError("No data rows parsed from RSS TLT file.")

    df = pd.DataFrame(rows)
    df = df.dropna(subset=["anomaly_c_native"])
    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    df = df[(df["month"] >= 1) & (df["month"] <= 12)]

    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P42] reading {raw_path.name}")
    df = _parse_rss_txt(raw_path)
    print(f"[P42] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P42] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="RSS TLT v4.0 Land+Ocean global mean, native 1979-1998 baseline (deg C). Satellite MSU/AMSU record.",
    )
    return out_path


if __name__ == "__main__":
    main()