# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L159 — Load NASA FIRMS global active fire detections (MODIS + VIIRS).

Source: NASA FIRMS API (https://firms.modaps.eosdis.nasa.gov/api/)
Auth:  MAP_KEY embedded in URL path (read from environment variables via utils.auth.firms_map_key)

Strategy:
  1. Download MODIS global fire detections for a full month (6 x 5-day windows)
  2. Download VIIRS NOAA-21 global fire detections (same windows)
  3. Save raw CSVs to data/raw/firms/

Each CSV row = one fire detection (lat, lon, brightness, FRP, date, satellite, etc.)
Country-level aggregation done in P159 via spatial join.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.auth import firms_map_key
from utils.provenance import stamp_extraction

SOURCE_ID = "FIRMS"
BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"
SATELLITES = [
    ("MODIS_NRT", "MODIS"),
    ("VIIRS_NOAA21_NRT", "VIIRS_NOAA21"),
]
DAYS_PER_WINDOW = 5  # NRT products max out at 5 days


def _first_of_month(date: dt.date) -> dt.date:
    return date.replace(day=1)


def _last_of_month(date: dt.date) -> dt.date:
    if date.month == 12:
        return date.replace(year=date.year + 1, month=1, day=1) - dt.timedelta(days=1)
    return date.replace(month=date.month + 1, day=1) - dt.timedelta(days=1)


def main() -> Path:
    key = firms_map_key()
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "firms"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Process the most recently completed month
    today = dt.date.today()
    if today.month == 1:
        last_month = dt.date(today.year - 1, 12, 1)
    else:
        last_month = dt.date(today.year, today.month - 1, 1)
    month_start = _first_of_month(last_month)
    month_end = _last_of_month(last_month)

    # Build 5-day windows: 1st, 6th, 11th, 16th, 21st, 26th
    windows = []
    d = month_start
    while d <= month_end:
        windows.append(d)
        d += dt.timedelta(days=DAYS_PER_WINDOW)

    month_tag = month_start.strftime("%Y%m")
    print(f"[L159] target month: {month_tag} "
          f"({month_start} to {month_end}, {len(windows)} windows)")

    total_rows = 0
    saved_files: list[Path] = []

    for sat_source, sat_label in SATELLITES:
        for wdate in windows:
            date_str = wdate.strftime("%Y-%m-%d")
            url = f"{BASE_URL}/{key}/{sat_source}/world/{DAYS_PER_WINDOW}/{date_str}"
            fname = f"{sat_label}_{date_str}_{DAYS_PER_WINDOW}d.csv"
            fpath = out_dir / fname

            print(f"[L159] GET {sat_label:>12} {date_str}... ", end="", flush=True)
            try:
                r = requests.get(url, timeout=120)
                r.raise_for_status()
            except requests.HTTPError as e:
                status = e.response.status_code if e.response else "?"
                print(f"HTTP {status} (skipping)")
                continue

            csv_text = r.text
            fpath.write_text(csv_text, encoding="utf-8")
            n_rows = max(0, csv_text.count("\n") - 1) if csv_text.strip() else 0
            total_rows += n_rows
            saved_files.append(fpath)
            print(f"{n_rows} fires -> {fpath.name}")

    print(f"[L159] done: {total_rows} total fire detections, {len(saved_files)} files")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=f"{BASE_URL}/{key}/{{sat}}/world/{DAYS_PER_WINDOW}/{{date}}",
        out_path=out_dir,
        notes=f"Month {month_tag}: {total_rows} detections across "
              f"{len(saved_files)} files, {len(SATELLITES)} satellites "
              f"({DAYS_PER_WINDOW}-day windows; country endpoint 400 as of 2026-07)",
    )
    return out_dir


if __name__ == "__main__":
    main()