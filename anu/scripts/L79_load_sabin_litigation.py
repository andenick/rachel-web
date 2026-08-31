# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L79 — Load Sabin Center Climate Litigation Database.

Source: SABIN_LITIGATION — climatecasechart.com
LIMITATION: Next.js SPA — download=csv parameter triggers client-side JS.
Server returns HTML regardless of query string.
3,000+ cases, 15,000+ documents. Unified US + global database (Sept 2025 relaunch).

To get actual CSV: use Playwright to navigate to /search?cfn=target,
click the CSV download button, and capture the download stream.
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


SOURCE_ID = "SABIN_LITIGATION"
# The search page — CSV download is JS-triggered via Next.js
PAGE_URL = "https://www.climatecasechart.com/search?cfn=target"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "sabin_litigation"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Save the HTML page (CSV download is browser-only)
    out_path = out_dir / f"sabin_page_{date_tag}.html"
    print(f"[L79] GET {PAGE_URL}")
    print("[L79] NOTE: CSV download is JS-triggered (Next.js client-side).")
    print("[L79]       Server always returns HTML. Use Playwright to download CSV.")
    raw = http_get_bytes(PAGE_URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L79] saved HTML page {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Limitation note
    note_path = out_dir / f"BROWSER_ONLY_NOTE_{date_tag}.txt"
    note_path.write_text(
        "Sabin Climate Litigation CSV download requires a browser (Next.js SPA).\n"
        "The server returns HTML regardless of download=csv query string.\n"
        "Workaround: use Playwright to navigate to /search?cfn=target, click CSV export.\n"
        f"Page saved as HTML for reference: {out_path.name}\n"
        "API endpoints tested: /api/cases (404), /api/data (404), /_next/data/ (404)\n",
        encoding="utf-8",
    )

    stamp_extraction(
        source_id=SOURCE_ID,
        url=PAGE_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes="BROWSER-ONLY — saved HTML page. CSV export is JS-triggered (Next.js). Needs Playwright.",
    )
    return out_path


if __name__ == "__main__":
    main()