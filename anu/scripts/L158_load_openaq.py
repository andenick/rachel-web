# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L158 — Load OpenAQ v3 location metadata for global PM2.5 monitoring coverage.

Source: OpenAQ v3 API (https://api.openaq.org/v3/)
Auth:  X-API-Key header (read from environment variables via utils.auth.openaq_headers)

Strategy (v3 measurements endpoint 404; locations+countries are live):
  1. Fetch country list -> data/raw/openaq/countries.json
  2. Fetch global PM2.5 locations (no country filter, paginate through all)
  3. Each location = station metadata: coordinates, sensors, date ranges, provider

The global query is more efficient than per-country because there are ~130
countries with PM2.5 data but a single paginated global stream completes faster.
"""

from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.auth import openaq_headers
from utils.provenance import stamp_extraction

SOURCE_ID = "OPENAQ"
BASE_URL = "https://api.openaq.org/v3"
PARAMETER_PM25 = 2
PAGE_SIZE = 1000
MAX_PAGES = 40  # up to 40,000 locations (covers all PM2.5 stations globally)


def _fetch_page(url: str, headers: dict, timeout: int = 60) -> dict:
    r = requests.get(url, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r.json()


def main() -> Path:
    headers = openaq_headers()
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "openaq"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # --- 1. Country list ---
    print("[L158] fetching country list...")
    countries_url = f"{BASE_URL}/countries?limit=200"
    countries_data = _fetch_page(countries_url, headers)
    countries = countries_data.get("results", [])
    countries_path = out_dir / f"countries_{date_tag}.json"
    countries_path.write_text(json.dumps(countries_data, indent=2), encoding="utf-8")
    print(f"[L158] {len(countries)} countries -> {countries_path}")

    stamp_extraction(
        source_id=f"{SOURCE_ID}_countries",
        url=countries_url,
        out_path=countries_path,
        n_bytes=countries_path.stat().st_size,
    )

    # --- 2. Global PM2.5 locations (paginated) ---
    locs_dir = out_dir / "locations"
    locs_dir.mkdir(parents=True, exist_ok=True)
    all_locations: list[dict] = []
    base_url = f"{BASE_URL}/locations?parameter_id={PARAMETER_PM25}&limit={PAGE_SIZE}"

    for page in range(1, MAX_PAGES + 1):
        url = f"{base_url}&page={page}"
        try:
            data = _fetch_page(url, headers, timeout=60)
        except requests.HTTPError as e:
            print(f"[L158] page {page}: HTTP {e.response.status_code if e.response else '?'} (stopping)")
            break
        except Exception as e:
            print(f"[L158] page {page}: {e} (stopping)")
            break

        batch = data.get("results", [])
        if not batch:
            print(f"[L158] page {page}: 0 results (done)")
            break

        all_locations.extend(batch)
        print(f"[L158] page {page}: {len(batch)} locations "
              f"(total so far: {len(all_locations)})")

        if len(batch) < PAGE_SIZE:
            print(f"[L158] partial page ({len(batch)} < {PAGE_SIZE}) — complete")
            break

    # Save as single JSON array
    locs_path = out_dir / f"locations_pm25_{date_tag}.json"
    locs_path.write_text(json.dumps(all_locations, indent=2), encoding="utf-8")
    print(f"[L158] saved {len(all_locations)} locations -> {locs_path}")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=base_url,
        out_path=locs_path,
        n_bytes=locs_path.stat().st_size,
        notes=f"{len(all_locations)} PM2.5 locations, paginated global query, "
              f"v3 measurements endpoint 404 as of 2026-07",
    )
    return locs_path


if __name__ == "__main__":
    main()