# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L142 -- Load UAH MSU/AMSU Lower Troposphere Temperature v6.1.

Source: UAH (Christy/Spencer), academic license.
URL: https://www.nsstc.uah.edu/data/msu/v6.1/tlt/uahncdc_lt_6.1.txt

Format: fixed-width TXT, ~99 KB, monthly 1978-present, updated ~5th of month.
Columns: Year, Mo, Globe, Land, Ocean, NH, SH, Tropics, NoExt, SoExt,
         NoPol, SoPol, USA48, USA49, AUST

Wishlist ID: D020
Study: STUDY_01_GLOBAL_TEMPERATURE (supplementary satellite record)
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "UAH_TLT"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "uah_tlt"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"uahncdc_lt_6.1_{date_tag}.txt"

    print(f"[L142] GET {src.url}")
    raw = http_get_bytes(src.url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L142] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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