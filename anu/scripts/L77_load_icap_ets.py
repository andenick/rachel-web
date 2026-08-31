# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L77 — Load ICAP Emissions Trading Scheme (ETS) Map data.

Source: ICAP_ETS — icapcarbonaction.com/en/ets
LIMITATION: CSV download (?format=csv) is handled by Drupal JS client-side.
Server returns HTML regardless of query string or Accept headers.
This script saves the raw HTML page and documents the limitation.

To get actual CSV: use Playwright/browser to visit the page,
click the CSV export button, and capture the download stream.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "ICAP_ETS"
# The page URL — CSV export is JS-triggered, not server-side
PAGE_URL = "https://icapcarbonaction.com/en/ets"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "icap_ets"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Save the HTML page (CSV download is browser-only)
    out_path = out_dir / f"icap_ets_page_{date_tag}.html"
    print(f"[L77] GET {PAGE_URL}")
    print("[L77] NOTE: CSV export is JS-triggered (Drupal views_data_export).")
    print("[L77]       Server always returns HTML. Use Playwright to download CSV.")
    raw = http_get_bytes(PAGE_URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L77] saved HTML page {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Also write a limitation note alongside
    note_path = out_dir / f"BROWSER_ONLY_NOTE_{date_tag}.txt"
    note_path.write_text(
        "ICAP ETS CSV download requires a browser (Drupal JS).\n"
        "The server returns HTML regardless of ?format=csv query string.\n"
        "Workaround: use Playwright to navigate to /en/ets, click CSV export.\n"
        f"Page saved as HTML for reference: {out_path.name}\n",
        encoding="utf-8",
    )

    stamp_extraction(
        source_id=SOURCE_ID,
        url=PAGE_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes="BROWSER-ONLY — saved HTML page. CSV export is JS-triggered (Drupal). Needs Playwright.",
    )
    return out_path


if __name__ == "__main__":
    main()