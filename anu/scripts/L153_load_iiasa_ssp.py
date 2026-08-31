# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L153 — Load IIASA SSP Database (Shared Socioeconomic Pathways).

Source: IIASA_SSP_DB — ssp.apps.ece.iiasa.ac.at (Scenario Explorer)
Registration: free. Guest login available.

LIMITATION: Full Scenario Explorer is an SPA with guest-login flow.
XLSX download URLs are dynamically generated after login.
This script saves the portal page + provides clear download instructions.

The SSP database contains: population, GDP, urbanization, and other
socioeconomic drivers for 5 SSP scenarios at country level.
Finalized 2015; IAM elaborations through 2018. ~100 MB tabular data.

Workaround: Use Playwright to login as guest, navigate to download section,
and capture the XLSX download.
"""

from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "IIASA_SSP_DB"
PAGE_URL = "https://ssp.apps.ece.iiasa.ac.at/"
# Old URL redirects here; data also available via Zenodo mirrors


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "iiasa_ssp"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    print("[L153] IIASA SSP Database requires guest login (free).")
    print("[L153] Full XLSX download is behind Scenario Explorer SPA.")
    out_path = out_dir / f"iiasa_ssp_page_{date_tag}.html"
    try:
        raw = http_get_bytes(PAGE_URL)
        out_path.write_bytes(raw)
        n_bytes = out_path.stat().st_size
        md5 = md5_of_file(out_path)
        print(f"[L153] saved portal page {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")
    except Exception as e:
        print(f"[L153] page fetch failed: {e}")
        out_path = out_dir
        n_bytes = 0
        md5 = "N/A"

    note = {
        "source": "IIASA_SSP_DB",
        "wishlist_id": "D100",
        "url": PAGE_URL,
        "access": "guest_login",
        "instructions": (
            "1. Navigate to ssp.apps.ece.iiasa.ac.at/\n"
            "2. Click 'Login as Guest'\n"
            "3. Navigate to download section\n"
            "4. Download XLSX/CSV for desired SSP variables\n"
            "Variables: population, GDP (PPP and MER), urbanization rate\n"
            "Scenarios: SSP1-5 (baseline) + some policy variants\n"
            "Resolution: country-level, 2010-2100 (10-year steps)"
        ),
        "workaround": "Use Playwright for guest-login flow + download capture.",
        "zenodo_mirror": "Check https://zenodo.org for IIASA SSP data mirrors.",
        "captured_date": date_tag,
    }
    note_path = out_dir / f"iiasa_ssp_note_{date_tag}.json"
    note_path.write_text(json.dumps(note, indent=2, ensure_ascii=False), encoding="utf-8")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=PAGE_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes="Guest login required. XLSX download behind Scenario Explorer SPA. Needs Playwright.",
    )
    return out_path


if __name__ == "__main__":
    main()