# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P04 - Process Berkeley Earth Land+Ocean raw TXT into a tidy monthly anomaly parquet.

Input:  data/raw/berkeley_earth/Land_and_Ocean_complete_*.txt
Output: data/processed/berkeley_earth_monthly.parquet

Schema:
    date                 : datetime64[ns, UTC]  (month start)
    year                 : int
    month                : int (1-12)
    anomaly_c_native     : float (native baseline 1951-1980, Celsius)
    source_id, extracted_at, processed_at  (provenance stamps)

Native baseline: Jan 1951 - Dec 1980 (per Berkeley Earth file header).

Source file contains TWO data blocks:
  1. Air-temperature-above-sea-ice version (recommended by Berkeley Earth; used here)
  2. Water-temperature-below-sea-ice version (skipped)
The first block runs from line ~87 to a second '%' header that introduces block 2.
We read only block 1 by stopping at the first '%' line encountered after data starts.

Columns in each data block (whitespace-separated):
    Year, Month, Monthly Anomaly, Monthly Unc.,
    Annual Anomaly, Annual Unc.,
    Five-year Anomaly, Five-year Unc.,
    Ten-year Anomaly, Ten-year Unc.,
    Twenty-year Anomaly, Twenty-year Unc.
"""

from __future__ import annotations
import sys
from io import StringIO
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "BERKELEY_EARTH"
SERIES_ID = "berkeley_earth_monthly"

_COL_NAMES = [
    "year", "month",
    "monthly_anom", "monthly_unc",
    "annual_anom", "annual_unc",
    "fiveyr_anom", "fiveyr_unc",
    "tenyr_anom", "tenyr_unc",
    "twentyyr_anom", "twentyyr_unc",
]


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "berkeley_earth"
    candidates = sorted(raw_dir.glob("Land_and_Ocean_complete_*.txt"))
    if not candidates:
        raise FileNotFoundError(f"No Berkeley Earth raw file in {raw_dir}; run L04 first.")
    return candidates[-1]


def _extract_first_data_block(path: Path) -> str:
    """Return only the first (air-temperature-above-sea-ice) data block as text.

    The file structure is:
        % ...header (many lines)...
        <data block 1: 1850-01 .. present>
        % Global Average Temperature Anomaly with Sea Ice Temperature Inferred...
        % ...sub-header...
        <data block 2: duplicate years using water-below-ice variant>
    We stop the moment we see a '%' line AFTER having started collecting data.
    """
    out: list[str] = []
    seen_data = False
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("%"):
                if seen_data:
                    break  # start of block 2
                continue
            out.append(line)
            seen_data = True
    return "".join(out)


def _parse_berkeley_earth_txt(path: Path) -> pd.DataFrame:
    """Parse the Berkeley Earth Land+Ocean complete TXT (block 1 only)."""
    block_text = _extract_first_data_block(path)
    df = pd.read_csv(
        StringIO(block_text),
        sep=r"\s+",
        header=None,
        names=_COL_NAMES,
        na_values=["NaN"],
        engine="python",
    )

    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    df["anomaly_c_native"] = pd.to_numeric(df["monthly_anom"], errors="coerce")
    df = df.dropna(subset=["anomaly_c_native"]).copy()

    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )

    df = df.sort_values("date").reset_index(drop=True)
    return df[["date", "year", "month", "anomaly_c_native"]]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P04] reading {raw_path.name}")
    df = _parse_berkeley_earth_txt(raw_path)
    print(f"[P04] parsed {len(df):,} monthly rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P04] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes=(
            "Native baseline 1951-1980 Celsius (air-temp-above-sea-ice variant); "
            "re-baseline to 1991-2020 at M01 merge step"
        ),
    )
    return out_path


if __name__ == "__main__":
    main()
