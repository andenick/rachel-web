# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L80 — Climate Action Tracker (CAT) portal-only source.

Source: CAT_TRACKER — climateactiontracker.org
LIMITATION: Full portal-only. Data Explorer at /cat-data-explorer/ is JS SPA.
Per-country CSV downloads available via interactive UI (click 'Download scenario data').
No bulk API, no server-side CSV endpoint.

This script:
1. Downloads the main CAT page + Data Explorer page as HTML for reference
2. Documents the known per-country download URL pattern
3. Saves a structured note with the limiation

Covers 40+ countries + EU: historical emissions, targets/pledges,
policy projections, and Fair Share data vs 1.5C benchmarks.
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


SOURCE_ID = "CAT_TRACKER"
PAGES = {
    "main": "https://climateactiontracker.org/",
    "data_explorer": "https://climateactiontracker.org/cat-data-explorer/",
    "countries": "https://climateactiontracker.org/countries/",
    "methodology": "https://climateactiontracker.org/methodology/",
}
# Known per-country data explorer URL pattern (not a bulk API):
# https://climateactiontracker.org/countries/{country-slug}/


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "cat_tracker"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    print("[L80] CAT Tracker is PORTAL-ONLY — no bulk API or server-side CSV.")
    print("[L80] Data Explorer at /cat-data-explorer/ provides per-country CSV downloads.")
    print("[L80] Saving HTML pages for reference. Full download needs Playwright.")
    saved = []
    for label, url in PAGES.items():
        out_path = out_dir / f"cat_{label}_{date_tag}.html"
        try:
            print(f"[L80]   GET {url}")
            raw = http_get_bytes(url)
            out_path.write_bytes(raw)
            n_bytes = out_path.stat().st_size
            print(f"[L80]   saved {out_path} ({n_bytes:,} bytes)")
            saved.append(out_path)
        except Exception as e:
            print(f"[L80]   FAILED {label}: {e}")

    # Save structured limitation note
    note = {
        "source": "CAT_TRACKER",
        "wishlist_id": "D104",
        "access": "portal_only",
        "download_approach": (
            "Per-country CSV downloads from Data Explorer. "
            "Navigate to /cat-data-explorer/, select country, "
            "click 'Download scenario data' / 'Download Fair Share data'. "
            "No bulk API available."
        ),
        "countries_covered": "40+ countries + EU",
        "data_types": [
            "historical_emissions",
            "targets_and_pledges",
            "policy_projections",
            "fair_share_vs_1_5C",
        ],
        "workaround": "Use Playwright to iterate countries and capture CSV downloads.",
        "captured_date": date_tag,
    }
    note_path = out_dir / f"cat_portal_only_note_{date_tag}.json"
    note_path.write_text(json.dumps(note, indent=2, ensure_ascii=False), encoding="utf-8")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=PAGES["main"],
        out_path=saved[0] if saved else out_dir,
        n_bytes=sum(p.stat().st_size for p in saved if p.exists()),
        md5="N/A (multiple pages)",
        notes="PORTAL-ONLY — saved HTML pages. Bulk CSV download needs Playwright per-country iteration.",
    )
    return saved[0] if saved else out_dir


if __name__ == "__main__":
    main()