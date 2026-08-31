# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L32 — Load ERSST v5 monthly gridded SST (NOAA/NCEI).

Source: NOAA ERSST v5
URL: https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/netcdf/ersst.v5.202412.nc
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file, http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "ERSST_V5"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ersst_v5"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"ersst.v5.{date_tag}.nc"

    print(f"[L32] GET {src.url}")
    try:
        # small file (~168 KB) — simple byte fetch is fine
        raw = http_get_bytes(src.url, timeout=300)
        out_path.write_bytes(raw)
    except Exception:
        # fallback to streaming download
        print("[L32] byte fetch failed, trying stream download...")
        http_download_to_file(src.url, out_path, timeout=300, expected_min_bytes=100_000)

    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L32] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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