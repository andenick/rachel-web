# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L143 — Load WGMS Fluctuations of Glaciers (FoG) Database.

Source: World Glacier Monitoring Service, University of Zurich.
URL: https://wgms.ch/downloads/DOI-WGMS-FoG-2026-02-10.zip
Format: ZIP of CSV files (~868 MB)
License: CC BY 4.0
DOI: 10.5904/wgms-fog-2026-02-10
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

SOURCE_ID = "WGMS_GLACIERS"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "wgms"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    zip_out = out_dir / f"wgms_fog_{date_tag}.zip"

    print(f"[L143] GET {src.url}")
    print(f"[L143] downloading ~868 MB (this may take several minutes) ...")
    http_download_to_file(
        src.url,
        zip_out,
        expected_min_bytes=100_000_000,  # at least 100 MB
        timeout=600,  # 10 min for large file
    )

    n_bytes = zip_out.stat().st_size
    md5 = md5_of_file(zip_out)
    print(f"[L143] saved {zip_out}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Extract the ZIP to a content directory so downstream scripts can read CSVs
    extract_dir = out_dir / f"wgms_fog_{date_tag}"
    extract_dir.mkdir(parents=True, exist_ok=True)
    print(f"[L143] extracting to {extract_dir} ...")
    with zipfile.ZipFile(zip_out, "r") as zf:
        zf.extractall(extract_dir)
    csv_count = len(list(extract_dir.rglob("*.csv")))
    print(f"[L143] extracted {csv_count} CSV file(s)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=zip_out,
        n_bytes=n_bytes,
        md5=md5,
        notes=f"WGMS FoG {date_tag}; {csv_count} CSVs extracted to {extract_dir.name}",
    )
    return zip_out


if __name__ == "__main__":
    main()