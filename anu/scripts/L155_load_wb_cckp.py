# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L155 — Load World Bank Climate Change Knowledge Portal (CCKP) data.

Source: WB_CCKP — climateknowledgeportal.worldbank.org
Cloudflare-protected API + download portal. Curl/requests blocked (403).

This script:
1. Saves the download portal page + API root as HTML for reference
2. Documents the API structure and known endpoints
3. Provides instructions for browser-based download

API endpoints (all Cloudflare-protected):
  /api/country/             — list of countries
  /api/climate-data/        — climate data by country
  /api/projection-data/     — projections by country/model/scenario

Workaround: use Playwright with browser profile to access API endpoints.
"""

from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_get_bytes
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "WB_CCKP"
PAGE_URLS = {
    "download": "https://climateknowledgeportal.worldbank.org/download-data",
    "api_root": "https://climateknowledgeportal.worldbank.org/api/",
}
# Known API structure (from GitHub: github.com/worldbank/climateknowledgeportal)
API_ENDPOINTS = [
    "/api/country/",
    "/api/climate-data/",
    "/api/projection-data/",
    "/api/historical-data/",
]


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "wb_cckp"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    print("[L155] World Bank CCKP is Cloudflare-protected (curl returns 403).")
    print("[L155] API access requires browser-like headers or Playwright.")
    saved = []
    for label, url in PAGE_URLS.items():
        out_path = out_dir / f"wb_cckp_{label}_{date_tag}.html"
        try:
            print(f"[L155]   GET {url}")
            raw = http_get_bytes(url)
            out_path.write_bytes(raw)
            n_bytes = out_path.stat().st_size
            print(f"[L155]   saved {out_path} ({n_bytes:,} bytes)")
            saved.append(out_path)
        except Exception as e:
            print(f"[L155]   FAILED {label}: {e}")

    note = {
        "source": "WB_CCKP",
        "wishlist_id": "D102",
        "access": "web_portal_api",
        "protection": "Cloudflare anti-bot (curl returns 403)",
        "api_endpoints": API_ENDPOINTS,
        "workaround": (
            "Use Playwright with browser profile. Navigate to download-data page, "
            "use the interactive download tool per country, or call API endpoints "
            "with browser-cookie session."
        ),
        "github_repo": "https://github.com/worldbank/climateknowledgeportal",
        "data_coverage": (
            "Country-level and sub-national climate projections derived from CMIP6. "
            "Historical observations (CRU TS4) + projections. "
            "Pre-aggregated statistics — far smaller than raw gridded data."
        ),
        "captured_date": date_tag,
    }
    note_path = out_dir / f"wb_cckp_note_{date_tag}.json"
    note_path.write_text(json.dumps(note, indent=2, ensure_ascii=False), encoding="utf-8")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=PAGE_URLS["download"],
        out_path=saved[0] if saved else out_dir,
        n_bytes=sum(p.stat().st_size for p in saved if p.exists()),
        md5="N/A (Cloudflare blocked API)",
        notes="Cloudflare-protected. API access needs Playwright. Saved HTML pages for reference.",
    )
    return saved[0] if saved else out_dir


if __name__ == "__main__":
    main()