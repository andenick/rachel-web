# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L36 — Load SODA 3.3.1 ocean reanalysis global surface temperature via ERDDAP.

Source: SODA (Simple Ocean Data Assimilation, UMD)
URL: ERDDAP CSV subset — global mean temperature, surface level
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file, http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "SODA"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "soda"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"soda331_temp_surface_{date_tag}.csv"

    print(f"[L36] GET ERDDAP CSV subset...")
    try:
        http_download_to_file(src.url, out_path, timeout=600, expected_min_bytes=5_000)
    except Exception as e:
        print(f"[L36] stream download failed ({e}), trying byte fetch...")
        raw = http_get_bytes(src.url, timeout=600)
        out_path.write_bytes(raw)

    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L36] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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