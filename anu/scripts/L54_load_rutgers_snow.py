# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L54 -- Load Rutgers NH Snow Cover Extent (weekly CDR v01r01).

Source: Rutgers University Global Snow Lab / NOAA NCEI CDR.
URL: https://climate.rutgers.edu/snowcover/files/wkcov.nhland.txt

Legacy text format: year, week_number, snow_area_km2.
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


SOURCE_ID = "RUTGERS_SNOW"


def _parse_rutgers_text(raw: str) -> pd.DataFrame:
    """Parse Rutgers space-delimited format: year, week (1-52/53), area_km2."""
    rows = []
    for line in raw.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            year = int(parts[0])
            week = int(parts[1])
            area = float(parts[2])
            rows.append({"year": year, "week": week, "snow_area_km2": area})
        except (ValueError, IndexError):
            continue

    df = pd.DataFrame(rows)
    df = df.sort_values(["year", "week"]).reset_index(drop=True)
    # Approximate date as mid-week (Wednesday) -- week 1 starts Jan 1
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-01-01", utc=True
    ) + pd.to_timedelta((df["week"] - 1) * 7 + 3, unit="D")
    return df[["date", "year", "week", "snow_area_km2"]]


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "rutgers_snow"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"[L54] GET {src.url}")
    raw_bytes = http_get_bytes(src.url)
    raw_text = raw_bytes.decode("utf-8", errors="replace")
    n_bytes = len(raw_bytes)
    print(f"[L54] downloaded {n_bytes:,} bytes")

    df = _parse_rutgers_text(raw_text)
    print(f"[L54] parsed {len(df):,} weekly records "
          f"(range: {df['year'].min()}-{df['year'].max()})")

    out_path = raw_dir / "rutgers_nh_snow_weekly.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[L54] saved {out_path}")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=out_path,
        n_bytes=n_bytes,
        notes="Rutgers NH Snow Cover CDR v01r01. Weekly area in km2. "
              "1966-present. Dates approximated to mid-week.",
    )
    return out_path


if __name__ == "__main__":
    main()