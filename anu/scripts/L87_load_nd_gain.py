# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L87 -- Load ND-GAIN Country Index (Notre Dame Global Adaptation Initiative).

Source: University of Notre Dame.
URL: https://gain.nd.edu/assets/647440/ndgain_countryindex_2026.zip

Requires User-Agent + Referer headers (returns 403 without).
ZIP of multiple CSV files covering 180+ countries, 2005-2024.
"""

from __future__ import annotations
import datetime as dt
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "ND_GAIN"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "nd_gain"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    zip_path = out_dir / f"ndgain_countryindex_{date_tag}.zip"

    headers = {
        "User-Agent": "Rachel-AnuData/2.0 (climate data aggregator)",
        "Referer": "https://gain.nd.edu/our-work/country-index/download-data/",
    }

    print(f"[L87] GET {src.url}  (with UA + Referer)")
    http_download_to_file(src.url, zip_path, headers=headers, timeout=180)
    md5 = md5_of_file(zip_path)
    n_bytes = zip_path.stat().st_size
    print(f"[L87] saved {zip_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Unzip into raw dir
    extracted_dir = out_dir / "extracted"
    extracted_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        print(f"[L87] unzipping {len(names)} files to {extracted_dir}...")
        zf.extractall(extracted_dir)
    for name in names:
        print(f"[L87]   {name}")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=zip_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=src.notes,
    )
    return zip_path


if __name__ == "__main__":
    main()