# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L56 -- Load US Drought Monitor weekly national statistics (NDMC/USDA/NOAA).

Source: US Drought Monitor REST API.
URL: https://usdmdataservices.unl.edu/api/NationalAreaStatistics/GetDownload

Returns CSV of weekly D0-D4 percent area for contiguous US.
Parses and saves as parquet.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.download import http_get_bytes
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

# Older versions of requests need a User-Agent hint
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "text/csv,application/json"}


SOURCE_ID = "US_DROUGHT_MONITOR"
API_URL = (
    "https://usdmdataservices.unl.edu/api/"
    "USStatistics/GetDroughtSeverityStatisticsByAreaPercent"
    "?aoi=us&startdate=1/1/2000&enddate=1/1/2030&statisticsType=1"
)


def _parse_usdm_csv(raw: bytes) -> pd.DataFrame:
    """USD REST API (v2) returns CSV with columns:
    MapDate, AreaOfInterest, None, D0, D1, D2, D3, D4, ValidStart, ValidEnd, StatisticFormatID
    where category values are percent area. AreaOfInterest is CONUS for aoi=us."""
    import io
    df = pd.read_csv(io.BytesIO(raw), na_values=["-9999", ""])
    print(f"[L56] CSV columns: {list(df.columns)}")

    # Locate date column (MapDate) and category columns
    date_col = None
    for c in df.columns:
        if "date" in c.lower() or "map" in c.lower():
            date_col = c
            break
    if date_col is None:
        date_col = df.columns[0]

    cat_cols = [c for c in df.columns if c.strip() in ("None", "D0", "D1", "D2", "D3", "D4")]
    if not cat_cols:
        cat_cols = [c for c in df.columns[1:] if pd.api.types.is_numeric_dtype(df[c])]
        if not cat_cols:
            cat_cols = list(df.columns[1:4])  # fallback

    df["date"] = pd.to_datetime(df[date_col], utc=True, errors="coerce", format="%Y%m%d")
    df = df.dropna(subset=["date"])

    keep = {"date": df["date"]}
    for c in cat_cols:
        try:
            keep[f"pct_area_{c.strip().lower()}"] = pd.to_numeric(df[c], errors="coerce")
        except Exception:
            pass

    out = pd.DataFrame(keep)
    out = out.sort_values("date").reset_index(drop=True)
    return out


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "usdm"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"[L56] fetching US Drought Monitor national statistics ...")
    raw = http_get_bytes(API_URL, headers=HEADERS)
    n_bytes = len(raw)
    print(f"[L56] downloaded {n_bytes:,} bytes")

    df = _parse_usdm_csv(raw)
    print(f"[L56] parsed {len(df):,} weekly records "
          f"({df['date'].min().date()} -> {df['date'].max().date()})")

    out_path = raw_dir / "usdm_national_weekly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L56] saved {out_path}")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=API_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        notes="USDM REST API. Weekly D0-D4 percent area for contiguous US. "
              "2000-present. Public domain (NDMC/USDA/NOAA).",
    )
    return out_path


if __name__ == "__main__":
    main()