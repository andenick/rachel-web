# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L02 - Load NOAA GlobalTemp v6 (combined land+ocean monthly temperature anomaly).

Source: NOAA NCEI GlobalTemp v6 - public domain.
URL: https://www.ncei.noaa.gov/data/noaa-global-surface-temperature/v6/access/timeseries/aravg.mon.land_ocean.90S.90N.v6.0.0.YYYYMM.asc

URL OVERRIDE: The registry entry in utils/sources.py carries an outdated date
stamp (...202504.asc) and points at the /access/ directory directly. The
current published file (verified 2026-05-24) lives under the /timeseries/
subdirectory with stamp ...202512.asc. We override the URL here rather than
mutating the shared sources.py registry. When NOAA publishes a newer monthly
release, update CURRENT_URL below (or refactor sources.py centrally).
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401  (loads credential env vars when authenticated sources run)
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "NOAA_GLOBALTEMP"

# Override the stale registry URL with the current published filename.
# Verified live at NOAA NCEI on 2026-05-24.
CURRENT_URL = (
    "https://www.ncei.noaa.gov/data/noaa-global-surface-temperature/"
    "v6/access/timeseries/aravg.mon.land_ocean.90S.90N.v6.0.0.202512.asc"
)


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    url = CURRENT_URL  # override; see module docstring
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "noaa_globaltemp"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"aravg_mon_land_ocean_{date_tag}.asc"

    print(f"[L02] GET {url}")
    raw = http_get_bytes(url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L02] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=url,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=(src.notes + " | URL overridden in L02 to current 202512 stamp under /timeseries/").strip(" |"),
    )
    return out_path


if __name__ == "__main__":
    main()
