# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L145 -- Load NCEP/NCAR Reanalysis 1 monthly surface air temperature.

Source: NOAA PSL, public domain.
URL: https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis/Monthlies/surface/air.mon.mean.nc

Format: NetCDF, ~28 MB, monthly 1948-2026-03, global 2.5x2.5 degree grid.
STATUS: FROZEN ARCHIVE -- NCEP R1 production stopped March 2026.
Wishlist ID: N08 (NEW -- not in v1 wishlist; historical context for Study 01)
Study: STUDY_01_GLOBAL_TEMPERATURE (historical reanalysis context)

Uses http_download_to_file for large NetCDF streaming.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "NCEP_R1_AIR"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ncep_r1"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"air.mon.mean_{date_tag}.nc"

    print(f"[L145] GET {src.url} (NetCDF, ~28 MB)")
    http_download_to_file(
        src.url,
        out_path,
        expected_min_bytes=20_000_000,  # sanity: should be ~28 MB
        timeout=300,
    )
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L145] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=(
            "FROZEN ARCHIVE: NCEP R1 production stopped March 2026. "
            + (src.notes if src.notes else "")
        ),
    )
    return out_path


if __name__ == "__main__":
    main()