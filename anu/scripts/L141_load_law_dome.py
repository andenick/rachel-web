# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L141 — Load Law Dome ice core CO2/CH4/N2O (2000 yr, MacFarling Meure 2006)."""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "LAW_DOME_GHG"
URL = "https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/law/law2006.txt"


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "law_dome"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"law2006_{dt.date.today().strftime('%Y%m%d')}.txt"
    print(f"[L141] GET {URL}")
    raw = http_get_bytes(URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    print(f"[L141] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, URL, out_path, n_bytes=out_path.stat().st_size, md5=md5,
                     notes="MacFarling Meure et al. 2006 Law Dome 2000-yr CO2/CH4/N2O")
    return out_path


if __name__ == "__main__":
    main()
