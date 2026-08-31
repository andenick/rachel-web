# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P44 — Process GTN-P permafrost data into site-level annual temperature series.

Input:  data/raw/gtnp/gtnp_data_*.json (JSON from API or manual download)
Output: data/processed/gtnp_permafrost.parquet

Schema:
    site_id          : str
    site_name        : str
    latitude         : float
    longitude        : float
    year             : int
    depth_m          : float  (measurement depth, meters)
    temperature_c    : float  (ground temperature, degrees C)
    active_layer_m   : float  (active layer thickness, meters; NaN for PT records)
    record_type      : str  ("permafrost_temperature" | "active_layer_thickness")
    source_id, extracted_at, processed_at  (provenance stamps)

NOTE: Parsing adapts to whatever JSON structure the GTN-P API returns.
      Schema inference is heuristic; update as GTN-P stabilizes their API.
"""

from __future__ import annotations
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "GTNP_PERMAFROST"
SERIES_ID = "gtnp_permafrost"


def _find_raw_files(raw_dir: Path) -> list[Path]:
    candidates = sorted(raw_dir.glob("gtnp_data_*.json"))
    if not candidates:
        raise FileNotFoundError(f"No GTNP JSON in {raw_dir}; run L44 first.")
    return candidates


def _flatten_gtnp(data: dict) -> list[dict]:
    """Heuristic JSON to flat rows for GTN-P data.

    The API may return a variety of structures. We attempt to handle:
    - List of site objects with measurements
    - Dict with nested "data" / "results" / "sites" keys
    """
    rows = []

    # Try top-level list
    records = []
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        # Try common nested keys
        for key in ("data", "results", "sites", "records", "features",
                     "permafrost_temperature", "active_layer"):
            if key in data:
                val = data[key]
                if isinstance(val, list):
                    records = val
                    break

    if not records:
        # No list found; try iterating over top-level keys
        if isinstance(data, dict):
            records = list(data.values())

    for rec in records:
        if not isinstance(rec, dict):
            continue

        # Extract common fields with safe fallbacks
        site_id = str(rec.get("site_id", rec.get("id", rec.get("site", ""))))
        site_name = str(rec.get("site_name", rec.get("name", rec.get("label", ""))))
        lat = _safe_float(rec.get("latitude", rec.get("lat", None)))
        lon = _safe_float(rec.get("longitude", rec.get("lon", rec.get("lng", None))))
        year = _safe_int(rec.get("year", rec.get("date", None)))
        depth = _safe_float(rec.get("depth", rec.get("depth_m", None)))
        temp = _safe_float(rec.get("temperature", rec.get("temp", rec.get("value",
                         rec.get("gt", rec.get("ground_temperature", None))))))
        alt = _safe_float(rec.get("active_layer_thickness", rec.get("alt", None)))

        if year is None or year < 1900 or year > 2030:
            continue

        # Determine record type
        rtype = "permafrost_temperature" if temp is not None else \
                "active_layer_thickness" if alt is not None else "unknown"

        rows.append({
            "site_id": site_id,
            "site_name": site_name,
            "latitude": lat,
            "longitude": lon,
            "year": year,
            "depth_m": depth,
            "temperature_c": temp,
            "active_layer_m": alt,
            "record_type": rtype,
        })

    return rows


def _safe_float(val) -> float | None:
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _safe_int(val) -> int | None:
    if val is None:
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


def main() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gtnp"
    files = _find_raw_files(raw_dir)

    all_rows = []
    for fp in files:
        print(f"[P44] reading {fp.name} ...")
        with open(fp, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        if isinstance(data, dict) and data.get("status") == "unavailable":
            print("[P44] GTN-P data marked unavailable; skipping.")
            continue

        rows = _flatten_gtnp(data)
        print(f"[P44] flattened {len(rows)} records")
        all_rows.extend(rows)

    if not all_rows:
        # Create empty output with correct schema
        print("[P44] no GTN-P records to process; writing empty schema file.")
        df = pd.DataFrame(columns=[
            "site_id", "site_name", "latitude", "longitude", "year",
            "depth_m", "temperature_c", "active_layer_m", "record_type",
        ])
    else:
        df = pd.DataFrame(all_rows)
        df = df.drop_duplicates(subset=["site_id", "year", "depth_m", "record_type"])
        df = df.sort_values(["site_id", "year", "depth_m"]).reset_index(drop=True)
        print(f"[P44] {len(df):,} unique records "
              f"({df['record_type'].value_counts().to_dict()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    col_order = ["site_id", "site_name", "latitude", "longitude", "year",
                 "depth_m", "temperature_c", "active_layer_m", "record_type"]
    col_order += [c for c in df.columns if c not in col_order]
    df = df[col_order]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P44] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=files,
        out_path=out_path,
        n_rows=len(df),
        notes="GTN-P permafrost temperature + active layer thickness. "
              "API data may be incomplete; see GTN-P website for updates.",
    )
    return out_path


if __name__ == "__main__":
    main()