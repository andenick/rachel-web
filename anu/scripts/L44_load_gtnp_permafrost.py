# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L44 — Load GTN-P Global Terrestrial Network for Permafrost data.

Source: GTN-P (Global Terrestrial Network for Permafrost).
URL: https://data.gtn-p.org/api/data (JSON API)

Format: JSON (API). License: CC BY 4.0.

STATUS 2026-07-05: The GTN-P /api/data endpoint returns HTTP 500 (data
retrieval broken). The /api/list-pt-datasets and /api/list-alt-datasets
endpoints work and return site metadata.  This loader saves the available
site listings and creates a data-unavailable marker.  When the data API is
restored, the loader can be re-run to fetch actual temperature/depth data.
"""
from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import requests
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

SOURCE_ID = "GTNP_PERMAFROST"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gtnp"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    s = requests.Session()
    s.headers["User-Agent"] = "Rachel-AnuData/2.0 (climate data aggregator)"

    # --- 1. Try API data endpoints ---
    data_ok = False
    for label, param in [("pt_data", "true"), ("alt_data", "true")]:
        try:
            url = f"https://data.gtn-p.org/api/data?{label}={param}"
            print(f"[L44] GET data?{label}={param} ...")
            r = s.get(url, timeout=30)
            if r.status_code == 200 and len(r.content) > 100:
                data_path = out_dir / f"gtnp_{label}_{date_tag}.json"
                data_path.write_bytes(r.content)
                print(f"[L44]   OK: {len(r.content):,} bytes")
                data_ok = True
            else:
                print(f"[L44]   HTTP {r.status_code}, {len(r.content)} bytes")
        except Exception as e:
            print(f"[L44]   ERROR: {e}")

    # --- 2. Fetch site/listings metadata (these endpoints work) ---
    listing_ok = False
    out_path = out_dir / f"gtnp_metadata_{date_tag}.json"

    combined: dict = {"extracted_at": date_tag, "data_available": data_ok}

    for label, url in [
        ("pt_datasets", "https://data.gtn-p.org/api/list-pt-datasets"),
        ("alt_datasets", "https://data.gtn-p.org/api/list-alt-datasets"),
    ]:
        try:
            print(f"[L44] GET list-{label} ...")
            r = s.get(url, timeout=30)
            if r.status_code == 200:
                data = r.json()
                n_datasets = len(data.get("datasets", []))
                print(f"[L44]   OK: {n_datasets} datasets listed")
                combined[label] = data
                listing_ok = True
            else:
                print(f"[L44]   HTTP {r.status_code}")
        except Exception as e:
            print(f"[L44]   ERROR: {e}")

    # --- 3. Write combined metadata + unavailable marker ---
    if listing_ok or data_ok:
        out_path.write_text(json.dumps(combined, indent=2, default=str))
        n_bytes = out_path.stat().st_size
    else:
        combined["error"] = "GTN-P API completely unavailable"
        out_path.write_text(json.dumps(combined, indent=2))
        n_bytes = out_path.stat().st_size

    print(f"[L44] saved {out_path}  ({n_bytes:,} bytes)")

    # --- 4. Write UNAVAILABLE.md if data API is down ---
    if not data_ok:
        unavailable_path = out_dir / "UNAVAILABLE.md"
        unavailable_path.write_text(
            f"# GTN-P Data — Currently Unavailable\n\n"
            f"**Date checked:** {date_tag}\n\n"
            f"**Status:** The GTN-P `/api/data` endpoint returns HTTP 500 "
            f"(Internal Server Error). The `/api/list-pt-datasets` and "
            f"`/api/list-alt-datasets` endpoints work and provide site "
            f"metadata ({'yes' if listing_ok else 'no'}).\n\n"
            f"**API documentation:** https://data.gtn-p.org/api/swagger\n"
            f"**Alternative data portal:** https://gtnp.arcticportal.org/\n"
            f"**PANGAEA (older GTN-P data):** https://doi.pangaea.de/10.1594/PANGAEA.884711\n\n"
            f"**Actions to retry:**\n"
            f"- `GET https://data.gtn-p.org/api/data?pt_data=true`\n"
            f"- `GET https://data.gtn-p.org/api/data?alt_data=true`\n\n"
            f"**Note:** The GTN-P website states 'Pre-compiled official data "
            f"products are currently not available.' This may indicate ongoing "
            f"infrastructure migration. Retry weekly.\n",
            encoding="utf-8",
        )
        print(f"[L44] Wrote UNAVAILABLE.md marker")

    stamp_extraction(
        source_id=SOURCE_ID,
        url="https://data.gtn-p.org/api",
        out_path=out_path,
        n_bytes=n_bytes,
        md5=None,
        notes=(
            f"GTN-P metadata {date_tag}. "
            + ("Data API available." if data_ok else "Data API DOWN (HTTP 500). ")
            + ("Site listings saved." if listing_ok else "All endpoints down. ")
            + (src.notes if src.notes else "")
        ),
    )
    return out_path


if __name__ == "__main__":
    main()