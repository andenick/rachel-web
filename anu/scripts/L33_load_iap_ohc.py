# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L33 — Load IAP Ocean Heat Content v4.2 (decade ZIP of monthly NetCDF).

Source: IAP/CAS (Institute of Atmospheric Physics, Chinese Academy of Sciences)
URL: http://www.ocean.iap.ac.cn/ftp/cheng/IAPv4.2_Ocean_heat_content_0_6000m/2000_2009.zip
"""

from __future__ import annotations
import datetime as dt
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file, http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "IAP_OHC"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "iap_ohc"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    zip_path = out_dir / f"IAP_OHC_2000_2009_{date_tag}.zip"

    print(f"[L33] GET {src.url}")
    try:
        http_download_to_file(src.url, zip_path, timeout=1200, expected_min_bytes=50_000_000)
    except Exception as e:
        print(f"[L33] stream download failed ({e}), trying byte fetch...")
        raw = http_get_bytes(src.url, timeout=1200)
        zip_path.write_bytes(raw)

    md5 = md5_of_file(zip_path)
    n_bytes = zip_path.stat().st_size
    print(f"[L33] saved {zip_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Extract monthly NetCDF files
    extract_dir = out_dir / f"IAP_OHC_2000_2009_{date_tag}"
    extract_dir.mkdir(parents=True, exist_ok=True)
    print(f"[L33] extracting to {extract_dir.name}/...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        nc_files = [f for f in zf.namelist() if f.endswith(".nc")]
        zf.extractall(extract_dir)
    print(f"[L33] extracted {len(nc_files)} monthly NetCDF files")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=zip_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=f"{src.notes} Extracted {len(nc_files)} monthly NC files to {extract_dir.name}",
    )
    return extract_dir


if __name__ == "__main__":
    main()