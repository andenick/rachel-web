# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L47 — Load Arctic ROOS (Regional Ocean Observing System) metadata.

Source: Arctic ROOS under EuroGOOS (european Global Ocean Observing System).
URL: https://arctic.eurogoos.eu/download-category/in-situ-observations/
Format: Mostly PDF metadata sheets and gated downloads (requires WP login)
License: EuroGOOS open data policy

NOTE: As of 2026-07-04, the Arctic ROOS download pages redirect actual data
files through WordPress authentication (wp-login.php). Direct downloads without
login are not available for individual data products. This loader fetches the
available product catalog and metadata, but cannot ingest actual observation data
without authentication. For direct data access, see individual contributing
institutions (CERSAT/Ifremer, OGS, AWI, FMI, etc.).
"""
from __future__ import annotations
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

SOURCE_ID = "ARCTIC_ROOS"

DOWNLOAD_PAGE = "https://arctic.eurogoos.eu/download-category/in-situ-observations/"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "arctic_roos"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Fetch the downloads page
    print(f"[L47] GET {DOWNLOAD_PAGE}")
    html = http_get_bytes(DOWNLOAD_PAGE, timeout=30).decode("utf-8", errors="replace")

    # Extract product information from WPDM download blocks
    products = []
    # Pattern: wpdm-download-link with data-downloadurl
    dl_blocks = re.findall(
        r'<div[^>]*class="[^"]*w3eden[^"]*"[^>]*>.*?'
        r'data-downloadurl="([^"]+)".*?'
        r'<a[^>]*href="[^"]*\?wpdmdl=(\d+)[^"]*"[^>]*>(.*?)</a>',
        html, re.DOTALL | re.IGNORECASE,
    )
    for download_url, dl_id, content in dl_blocks:
        # Clean title
        title = re.sub(r"<[^>]+>", "", content).strip()
        if title:
            products.append({
                "title": title,
                "download_id": dl_id,
                "download_url": download_url,
            })

    # Also find all wpdm links
    wpdm_links = re.findall(r'href="([^"]*\?wpdmdl=\d+[^"]*)"[^>]*>(.*?)</a>',
                            html, re.DOTALL | re.IGNORECASE)
    for url, content in wpdm_links:
        title = re.sub(r"<[^>]+>", "", content).strip()
        dl_id_match = re.search(r"wpdmdl=(\d+)", url)
        if title and dl_id_match and dl_id_match.group(1) not in {p["download_id"] for p in products}:
            products.append({
                "title": title,
                "download_id": dl_id_match.group(1),
                "download_url": url,
            })

    metadata = {
        "extracted_at": date_tag,
        "source_url": DOWNLOAD_PAGE,
        "auth_required": True,
        "auth_method": "WordPress login (wp-login.php redirect)",
        "available_products": products,
        "contributing_institutions": [
            "CERSAT/Ifremer (sea ice drift)",
            "OGS (oceanographic moorings)",
            "AWI (CS2SMOS ice thickness)",
            "FMI (sea ice thickness)",
        ],
        "notes": (
            "Direct download requires WordPress login. "
            "Individual datasets available from contributing institutions directly. "
            "See https://arctic.eurogoos.eu for current data access options."
        ),
    }

    out_path = out_dir / f"arctic_roos_catalog_{date_tag}.json"
    out_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False))
    n_bytes = out_path.stat().st_size
    print(f"[L47] saved catalog with {len(products)} product(s) to {out_path}  ({n_bytes:,} bytes)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=out_path,
        n_bytes=n_bytes,
        md5="",
        notes=f"Arctic ROOS metadata catalog; {len(products)} products logged. "
              "Data downloads gated behind WP login.",
    )
    return out_path


if __name__ == "__main__":
    main()