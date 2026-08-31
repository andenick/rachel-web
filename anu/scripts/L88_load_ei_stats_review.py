# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L88 — Load Energy Institute Statistical Review (via OWID energy proxy).

Source: EI_STATS_REVIEW — energyinst.org/statistical-review
Primary XLSX download: CloudFront CDN with bot detection (curl returns 403).
PROXY: OWID energy dataset already mirrors the full Statistical Review data.

OWID's energy-data GitHub repo:
  https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv

This loader is a thin wrapper — the actual data is loaded by L80_load_owid_energy.
L88 documents the EI source metadata and verifies OWID proxy availability.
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


SOURCE_ID = "EI_STATS_REVIEW"
PROXY_SOURCE_ID = "OWID_ENERGY"
# The actual EI XLSX URL (browser-only, CloudFront blocks curl)
EI_DIRECT_URL = (
    "https://www.energyinst.org/__data/assets/excel_doc/"
    "0019/1271136/EI-Stats-Review-All-Data.xlsx"
)
# OWID ETL pipeline mirrors this data — use it as proxy
OWID_ENERGY_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ei_stats_review"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # The EI Stats Review is already loaded via OWID_ENERGY (L80)
    # This loader records the proxy relationship
    print("[L88] Energy Institute Statistical Review — CloudFront-bot-blocked for direct download.")
    print("[L88] Using OWID energy dataset as proxy (already loaded by L80).")
    print(f"[L88] OWID proxy URL: {OWID_ENERGY_URL}")

    # Verify the proxy is available by checking the raw data directory
    owid_raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "owid_energy"
    owid_files = sorted(owid_raw_dir.glob("owid_energy_data_*.csv"))
    if owid_files:
        latest = owid_files[-1]
        print(f"[L88] OWID proxy data found: {latest.name} ({latest.stat().st_size:,} bytes)")
    else:
        print("[L88] WARNING: OWID energy data not yet loaded. Run L80 first.")

    # Save a proxy note
    note_path = out_dir / f"ei_proxy_note_{date_tag}.txt"
    note_content = (
        f"EI_STATS_REVIEW PROXY NOTE\n"
        f"==========================\n"
        f"Direct XLSX URL (browser-only): {EI_DIRECT_URL}\n"
        f"Proxy source: {PROXY_SOURCE_ID}\n"
        f"Proxy URL: {OWID_ENERGY_URL}\n"
        f"Reason: CloudFront CDN blocks curl/requests (403). OWID ETL pipeline mirrors the full dataset.\n"
        f"L80 (OWID_ENERGY) handles the actual download.\n"
        f"L88 is a metadata-only loader that documents this proxy relationship.\n"
    )
    note_path.write_text(note_content, encoding="utf-8")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=OWID_ENERGY_URL,
        out_path=note_path,
        n_bytes=0,
        md5="N/A (proxy via OWID_ENERGY)",
        notes=f"CloudFront-blocked. Using {PROXY_SOURCE_ID} as proxy. See {note_path.name}.",
    )
    return note_path


if __name__ == "__main__":
    main()