# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L37 — Load EN.4.2.2 subsurface ocean temperature monthly analysis (single month).

Source: Met Office EN4
URL: https://hadleyserver.metoffice.gov.uk/en4/data/en4-2-1/EN.4.2.2.p.analysis.g10.202605.nc.gz
  (CHANGED 2026-07: path updated to en4/data/en4-2-1/, filename now .p.analysis.*.nc.gz)
"""

from __future__ import annotations
import datetime as dt
import gzip
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file, http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "EN4"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "en4"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    gz_path = out_dir / f"EN.4.2.2.p.analysis.g10.202605_{date_tag}.nc.gz"
    out_path = out_dir / f"EN.4.2.2.p.analysis.g10.202605_{date_tag}.nc"

    print(f"[L37] GET {src.url}")
    try:
        http_download_to_file(src.url, gz_path, timeout=600, expected_min_bytes=10_000_000)
    except Exception as e:
        print(f"[L37] stream download failed ({e}), trying byte fetch...")
        raw = http_get_bytes(src.url, timeout=600)
        gz_path.write_bytes(raw)

    md5 = md5_of_file(gz_path)
    n_bytes = gz_path.stat().st_size
    print(f"[L37] saved {gz_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Decompress .nc.gz -> .nc
    print(f"[L37] decompressing to {out_path.name}...")
    with gzip.open(gz_path, "rb") as f_in:
        with open(out_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    print(f"[L37] decompressed {out_path.stat().st_size:,} bytes")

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