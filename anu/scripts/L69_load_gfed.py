# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L69 -- Load GFED5 global fire emissions (summary tables via HTTP).

Source: Global Fire Emissions Database GFED5, D086
URL:   https://www.globalfiredata.org/tables/

GFED5 provides global monthly burned area and emissions (C, CO2, CO, CH4,
PM2.5, BC, OC, NOx, SO2, NH3, and many VOCs) at 0.25 deg resolution.

FULL GRIDS ARE SFTP-ONLY (~100 GB). This loader downloads the summary tables
(global/monthly totals by region) from the public HTTP tables page.

CHANGE 2026-07: Tables are now .TXT (not .CSV), space-delimited fixed-width.
Key files: GFED5.1_C.txt (carbon), GFED5.1_CO2.txt, GFED5.1_DM.txt (burned area).
These pre-computed totals are tiny and sufficient for global trend analysis.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import requests
from utils.download import http_get_bytes, http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "GFED"

# GFED summary tables page lists direct CSV links
GFED_TABLES_PAGE = "https://www.globalfiredata.org/tables/"

# Known direct TXT URLs for summary tables (from tables page)
# These are space-delimited fixed-width text with annual totals by region
GFED_TXT_URLS = {
    "burned_area": (
        "https://www.globalfiredata.org/tables/"
        "GFED5.1_DM.txt"
    ),
    "c_emissions": (
        "https://www.globalfiredata.org/tables/"
        "GFED5.1_C.txt"
    ),
    "co2_emissions": (
        "https://www.globalfiredata.org/tables/"
        "GFED5.1_CO2.txt"
    ),
}


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gfed"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    downloaded = []
    for label, url in GFED_TXT_URLS.items():
        fname = f"gfed5_{label}_{date_tag}.txt"
        out_path = out_dir / fname
        try:
            print(f"[L69] GET {url}")
            raw = http_get_bytes(url)
            out_path.write_bytes(raw)
            n_bytes = out_path.stat().st_size
            downloaded.append((label, n_bytes))
            print(f"[L69]   {label}: {n_bytes:,} bytes")
        except Exception as e:
            print(f"[L69] WARNING: {label} download failed: {e}")
            # Write a placeholder file with error info
            out_path.write_text(
                f"# GFED5 {label} -- download failed\n"
                f"# URL: {url}\n# Error: {e}\n"
                f"# Manual download: {GFED_TABLES_PAGE}\n",
                encoding="utf-8",
            )

    if not downloaded:
        raise RuntimeError(
            f"All GFED5 TXT downloads failed. "
            f"Manual download from {GFED_TABLES_PAGE} required."
        )

    # Write a combined manifest
    manifest = out_dir / f"gfed5_manifest_{date_tag}.txt"
    manifest.write_text(
        "\n".join(f"{label}: {nbytes:,} bytes" for label, nbytes in downloaded),
        encoding="utf-8",
    )

    stamp_extraction(
        source_id=SOURCE_ID,
        url=GFED_TABLES_PAGE,
        out_path=manifest,
        n_bytes=manifest.stat().st_size,
        md5=None,
        notes=f"GFED5 summary tables from globalfiredata.org/tables/. "
              f"Downloaded {len(downloaded)}/{len(GFED_TXT_URLS)} TXT files: "
              + ", ".join(l for l, _ in downloaded) + ". "
              "Full grids (SFTP-only, ~100 GB) not downloaded. "
              "GFED5 replaces GFED4 as of 2025.",
    )
    return manifest


if __name__ == "__main__":
    main()