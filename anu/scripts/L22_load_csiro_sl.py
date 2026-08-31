# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L22 — Load CSIRO/ACECRC altimetry sea level fields (GMSL embedded).

Source: CSIRO Marine and Atmospheric Research / ACE CRC
STATUS 2026-07: UNAVAILABLE — ftp.csiro.au server is completely dead.
  No HTTPS mirror exists. CSIRO Data Access Portal (data.csiro.au) is JS-only SPA.
  Manual download may work via browser FTP client from:
    https://www.cmar.csiro.au/sealevel/sl_data_cmar.html
  Place file as: data/raw/csiro_sl/csiro_altimetry_gmsl.nc.gz
"""

from __future__ import annotations
import datetime as dt
import gzip
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "CSIRO_SL"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "csiro_sl"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Check for manually downloaded file
    candidates = sorted(out_dir.glob("*.nc.gz"))
    if candidates:
        gz_path = candidates[-1]
        nc_path = out_dir / gz_path.name.replace(".gz", "")
        n_bytes = gz_path.stat().st_size
        print(f"[L22] USING MANUAL DOWNLOAD: {gz_path}  ({n_bytes:,} bytes)")
    else:
        msg = (
            "[L22] UNAVAILABLE: ftp.csiro.au is dead, no HTTPS mirror.\n"
            f"  Manual download: {src.url}\n"
            f"  Place file in: {out_dir}/\n"
            "  Expected filename: csiro_altimetry_gmsl.nc.gz"
        )
        print(msg)
        raise FileNotFoundError(msg)

    # Decompress for processing
    print(f"[L22] decompressing to {nc_path.name}...")
    with gzip.open(gz_path, "rb") as f_in:
        with open(nc_path, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
    print(f"[L22] decompressed {nc_path.stat().st_size:,} bytes")

    stamp_extraction(
        source_id=SOURCE_ID,
        url="MANUAL — https://www.cmar.csiro.au/sealevel/sl_data_cmar.html",
        out_path=gz_path,
        n_bytes=n_bytes,
        md5=None,
        notes=src.notes,
    )
    return nc_path


if __name__ == "__main__":
    main()