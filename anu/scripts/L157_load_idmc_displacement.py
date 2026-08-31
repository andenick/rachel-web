# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L157 -- Load IDMC Global Internal Displacement Database (GIDD).

Source: Internal Displacement Monitoring Centre (IDMC), via HDX.
URL: https://data.humdata.org/dataset/gidd_conflict_disasters_context_sadd

Downloads IDMC displacement data (XLSX) from the HDX platform
using the HDX API for programmatic access.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "IDMC_DISPLACEMENT"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "idmc_displacement"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Try to download via HDX API resource
    out_path = out_dir / f"idmc_displacement_{date_tag}.xlsx"

    print(f"[L157] GET {src.url}")
    try:
        http_download_to_file(src.url, out_path, timeout=180)
    except Exception as exc:
        print(f"[L157] WARNING: direct download failed ({exc})")
        # Fallback: try IDMC API direct download
        fallback_url = "https://helix-tools-api.idmcdb.org/external-api/disaster/displacement_data/"
        print(f"[L157] Trying fallback API: {fallback_url}")
        raw = http_download_to_file(fallback_url, out_path, timeout=180)
        print(f"[L157] saved via fallback: {raw.name}")

    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L157] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=src.notes,
    )
    return out_path


if __name__ == "__main__":
    main()