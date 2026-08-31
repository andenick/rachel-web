# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L84 -- Load Bereiter et al. 2015 Antarctic CO2 composite (800 kyr).

Source: NOAA WDS Paleoclimatology.
URL: https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/antarctica2015co2composite-noaa.txt

NOAA Template v4.0 format: # comment header, tab-delimited columns.
Composite of EPICA Dome C, Vostok, Law Dome, WAIS Divide, Siple Dome, Talos Dome.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "BEREITER_CO2"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "bereiter_co2"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"bereiter_co2_{date_tag}.txt"

    print(f"[L84] GET {src.url}")
    raw = http_get_bytes(src.url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L84] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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