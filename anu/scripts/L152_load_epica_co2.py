# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L152 -- Load EPICA Dome C 800kyr CO2 record (Luthi et al. 2008).

Source: NOAA WDS Paleoclimatology -- EPICA Dome C ice core CO2.
URL: https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/epica_domec/edc-co2.txt

Columns: Age_yrBP (Gas Age, years BP), CO2_ppmv
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "EPICA_CO2"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "epica_co2"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"edc-co2_{date_tag}.txt"

    print(f"[L152] GET {src.url}")
    raw = http_get_bytes(src.url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L152] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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