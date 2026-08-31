# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L76 — Load Net Zero Tracker (Zenodo CSV direct download).

Source: NET_ZERO_TRACKER — Zenodo record 17143240
URL: https://zenodo.org/records/17143240
CSV file: Data_finalised_for_Zenodo_16_09(Sheet1).csv (~8.5 MB)
4,190 entities: 198 countries, 721 regions, 1,185 cities, 1,987 companies.

Replaces the old L122 which used OWID grapher CSV mirror.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction


SOURCE_ID = "NET_ZERO_TRACKER"
ZENODO_RECORD = "17143240"
ZENODO_FILENAME = "Data_finalised_for_Zenodo_16_09(Sheet1).csv"
DOWNLOAD_URL = (
    f"https://zenodo.org/records/{ZENODO_RECORD}/files/"
    f"{quote(ZENODO_FILENAME, safe='')}?download=1"
)


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "net_zero_tracker"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"net_zero_stocktake_{date_tag}.csv"

    print(f"[L76] GET {DOWNLOAD_URL}")
    raw = http_get_bytes(DOWNLOAD_URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L76] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=DOWNLOAD_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=f"Net Zero Stocktake 2025 from Zenodo record {ZENODO_RECORD}",
    )
    return out_path


if __name__ == "__main__":
    main()