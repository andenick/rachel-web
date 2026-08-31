# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L82 -- Load EPICA Dome C deuterium/temperature 800kyr record (Jouzel et al. 2007).

Source: NOAA WDS Paleoclimatology.
URL: https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/epica_domec/edc3deuttemp2007-noaa.txt

NOAA Template format: # comment header, then tab-delimited columns.
    Columns: Age (yr BP, EDC3 timescale), Deuterium (per mil), Temperature (deg C)
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "EPICA_TEMP"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "epica_temp"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"edc_temp_{date_tag}.txt"

    print(f"[L82] GET {src.url}")
    raw = http_get_bytes(src.url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L82] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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