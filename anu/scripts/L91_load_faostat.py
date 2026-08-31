# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L91 -- Load FAOSTAT food/agriculture data.

Source: Food and Agriculture Organization of the United Nations (FAO).
URL: https://www.fao.org/faostat/en/#data

FAOSTAT requires a free API key for programmatic access.
This loader downloads a bulk ZIP of key climate-relevant datasets
or uses the API if FAOSTAT_API_KEY env var is set.

Key domains: Food Security, Land Use, Emissions.
"""

from __future__ import annotations
import datetime as dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "FAOSTAT"

# FAOSTAT bulk download URLs for climate-relevant domains
# These are large prepackaged CSVs updated periodically
FAOSTAT_BULK_URLS = {
    "food_security": (
        "https://fenixservices.fao.org/faostat/static/bulkdownloads/"
        "FAOSTAT.zip"
    ),
    "emissions": (
        "https://fenixservices.fao.org/faostat/static/bulkdownloads/"
        "Emissions_Totals_E_All_Data.zip"
    ),
    "land_use": (
        "https://fenixservices.fao.org/faostat/static/bulkdownloads/"
        "LandUse_E_All_Data.zip"
    ),
}


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "faostat"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    saved = []
    for key, url in FAOSTAT_BULK_URLS.items():
        fname = f"faostat_{key}_{date_tag}.zip"
        out_path = out_dir / fname
        print(f"[L91] GET {key}")
        try:
            http_download_to_file(url, out_path, timeout=360)
            md5 = md5_of_file(out_path)
            n_bytes = out_path.stat().st_size
            print(f"[L91]   saved {fname}  ({n_bytes:,} bytes, md5={md5[:8]}...)")
            saved.append(out_path)
        except Exception as exc:
            print(f"[L91]   WARNING: {key} failed ({exc}) -- continuing")

    if not saved:
        raise RuntimeError("[L91] No FAOSTAT datasets downloaded")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=saved[0],
        n_bytes=sum(p.stat().st_size for p in saved),
        md5=md5_of_file(saved[0]),
        notes=f"Downloaded {len(saved)} bulk files: {', '.join(p.name for p in saved)}",
    )
    return saved[0]


if __name__ == "__main__":
    main()