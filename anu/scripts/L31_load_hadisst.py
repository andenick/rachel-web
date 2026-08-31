# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L31 — Load HadISST monthly gridded SST (Met Office Hadley Centre).

Source: HadISST — Met Office Hadley Centre
URL: https://hadleyserver.metoffice.gov.uk/hadisst/data/HadISST_sst.nc.gz
"""

from __future__ import annotations
import datetime as dt
import gzip
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "HADISST"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "hadisst"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    gz_path = out_dir / f"HadISST_sst_{date_tag}.nc.gz"
    nc_path = out_dir / f"HadISST_sst_{date_tag}.nc"

    print(f"[L31] GET {src.url}")
    raw = http_get_bytes(src.url, timeout=600)
    gz_path.write_bytes(raw)
    md5 = md5_of_file(gz_path)
    n_bytes = gz_path.stat().st_size
    print(f"[L31] saved {gz_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Decompress for processing
    print(f"[L31] decompressing to {nc_path.name}...")
    with gzip.open(gz_path, "rb") as f_in:
        with open(nc_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    print(f"[L31] decompressed {nc_path.stat().st_size:,} bytes")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=gz_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=src.notes,
    )
    return nc_path


if __name__ == "__main__":
    main()