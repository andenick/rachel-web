# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L140 — Load Vostok ice core CO2 (Petit et al. 1999, 420 kyr)."""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "VOSTOK_CO2"
URL = "https://www.ncei.noaa.gov/pub/data/paleo/icecore/antarctica/vostok/co2nat.txt"


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "vostok_co2"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"co2nat_{dt.date.today().strftime('%Y%m%d')}.txt"
    print(f"[L140] GET {URL}")
    raw = http_get_bytes(URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    print(f"[L140] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, URL, out_path, n_bytes=out_path.stat().st_size, md5=md5,
                     notes="Petit et al. 1999 Vostok CO2 record, ~420 kyr")
    return out_path


if __name__ == "__main__":
    main()
