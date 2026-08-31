# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P158 — Process OpenAQ v3 location data into country-level monitoring coverage table.

Input:  data/raw/openaq/locations_pm25_<date>.json  (global PM2.5 locations)
Output: data/processed/openaq_coverage.parquet

Schema per country:
    iso_code           : ISO 3166-1 alpha-2
    country_name       : string
    station_count      : int (total PM2.5 monitoring locations)
    sensor_count       : int (total sensors at these stations)
    param_coverage     : string (semicolon-delimited parameters)
    earliest_record    : datetime
    latest_record      : datetime
    providers          : string (semicolon-delimited unique providers)
    source_id, extracted_at, processed_at
"""

from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "OPENAQ"
SERIES_ID = "openaq_coverage"


def _find_latest_locations() -> Path:
    locs_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "openaq"
    candidates = sorted(locs_dir.glob("locations_pm25_*.json"))
    if not candidates:
        raise FileNotFoundError(f"No locations_pm25_*.json in {locs_dir}; run L158 first.")
    return candidates[-1]


def _parse_locations(file_path: Path) -> pd.DataFrame:
    locs = json.loads(file_path.read_text(encoding="utf-8"))
    if not locs:
        raise RuntimeError(f"Empty locations file: {file_path}")

    # Aggregate by country code
    by_country: dict[str, dict] = {}

    for loc in locs:
        country = loc.get("country", {})
        code = country.get("code", "??")
        name = country.get("name", "Unknown")

        if code not in by_country:
            by_country[code] = {
                "iso_code": code,
                "country_name": name,
                "station_count": 0,
                "sensor_count": 0,
                "params": set(),
                "providers": set(),
                "earliest": None,
                "latest": None,
            }

        rec = by_country[code]
        rec["station_count"] += 1

        # Sensors
        for sensor in loc.get("sensors", []):
            rec["sensor_count"] += 1
            pname = sensor.get("parameter", {}).get("name", "?")
            rec["params"].add(pname)

        # Provider
        pname = loc.get("provider", {}).get("name", "")
        if pname:
            rec["providers"].add(pname)

        # Date range (datetimeFirst/datetimeLast can be None, or {"utc": "..."})
        dfirst_raw = loc.get("datetimeFirst")
        dlast_raw = loc.get("datetimeLast")
        if dfirst_raw and isinstance(dfirst_raw, dict):
            dfirst = dfirst_raw.get("utc")
        else:
            dfirst = dfirst_raw
        if dlast_raw and isinstance(dlast_raw, dict):
            dlast = dlast_raw.get("utc")
        else:
            dlast = dlast_raw
        for val, key in [(dfirst, "earliest"), (dlast, "latest")]:
            if val:
                try:
                    d = pd.Timestamp(val)
                    cur = rec[key]
                    if cur is None:
                        rec[key] = d
                    elif key == "earliest" and d < cur:
                        rec[key] = d
                    elif key == "latest" and d > cur:
                        rec[key] = d
                except Exception:
                    pass

    rows = []
    for rec in by_country.values():
        rows.append({
            "iso_code": rec["iso_code"],
            "country_name": rec["country_name"],
            "station_count": rec["station_count"],
            "sensor_count": rec["sensor_count"],
            "param_coverage": ";".join(sorted(rec["params"])),
            "earliest_record": rec["earliest"],
            "latest_record": rec["latest"],
            "providers": ";".join(sorted(rec["providers"])),
        })

    df = pd.DataFrame(rows)
    df = df.sort_values("station_count", ascending=False).reset_index(drop=True)
    return df


def main() -> Path:
    locs_path = _find_latest_locations()
    print(f"[P158] reading {locs_path.name} ({locs_path.stat().st_size:,} bytes)")

    df = _parse_locations(locs_path)
    print(f"[P158] {len(df)} countries, {df['station_count'].sum():,} stations, "
          f"{df['sensor_count'].sum():,} sensors")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P158] wrote {out_path}  ({len(df)} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[locs_path],
        out_path=out_path,
        n_rows=len(df),
        notes=f"OpenAQ v3 PM2.5 location coverage; measurements endpoint 404 as of 2026-07",
    )
    return out_path


if __name__ == "__main__":
    main()