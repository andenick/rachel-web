# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L30 — Load NOAA NCEI Ocean Heat Content 0-2000m (yearly, world).

Wave 2a update (2026-07-06): Switched from 3-month basin dataset (stalled at 2010) to
yearly basin dataset (updated through 2025). The old 3-month URL is kept as comment
for provenance.
"""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "NOAA_OHC"
# Wave 2a: Switched to yearly basin time series (updated through 2025).
# Old 3-month URL (stalled at 2010):
#   https://www.ncei.noaa.gov/data/oceans/woa/DATA_ANALYSIS/3M_HEAT_CONTENT/DATA/basin/3month/h22-w0-2000m.dat
URL = "https://www.ncei.noaa.gov/data/oceans/woa/DATA_ANALYSIS/3M_HEAT_CONTENT/DATA/basin/yearly/h22-w0-2000m.dat"


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "noaa_ohc"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"ohc_h22-w0-2000m_{dt.date.today().strftime('%Y%m%d')}.dat"
    print(f"[L30] GET {URL}")
    raw = http_get_bytes(URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    print(f"[L30] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, URL, out_path, n_bytes=out_path.stat().st_size, md5=md5,
                     notes="NOAA NCEI World Ocean 0-2000m heat content, yearly basin")
    return out_path


if __name__ == "__main__":
    main()
