# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L66 -- Load NOAA HURDAT2 Atlantic hurricane best-track database.

Source: NOAA NHC HURDAT2, D088
URL:   https://www.nhc.noaa.gov/data/hurdat/hurdat2-1851-2025-02272026.txt

Atlantic basin: 1851-2025 (updated 2026-02-27). Comma-delimited text format
with 6-hourly positions, max winds, and central pressure.

NE/NC Pacific HURDAT2 also available (1949-2025) at a parallel URL.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "HURDAT2"

ATLANTIC_URL = (
    "https://www.nhc.noaa.gov/data/hurdat/"
    "hurdat2-1851-2025-02272026.txt"
)
PACIFIC_URL = (
    "https://www.nhc.noaa.gov/data/hurdat/"
    "hurdat2-nepac-1949-2025-02272026.txt"
)


def main(basin: str = "atlantic") -> Path:
    """Download one or both HURDAT2 basins.

    Parameters
    ----------
    basin : str
        "atlantic", "pacific", or "both"
    """
    basins = {
        "atlantic": ("atlantic", ATLANTIC_URL),
        "pacific": ("nepac", PACIFIC_URL),
    }
    if basin == "both":
        targets = list(basins.items())
    else:
        if basin not in basins:
            raise ValueError(f"Unknown basin '{basin}'. Use atlantic, pacific, or both.")
        targets = [(basin, basins[basin][1])]

    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "hurdat2"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    saved = []

    for bname, url in targets:
        fname = f"hurdat2_{bname}_{date_tag}.txt"
        out_path = out_dir / fname
        print(f"[L66] GET {url}")
        raw = http_get_bytes(url)
        out_path.write_bytes(raw)
        md5 = md5_of_file(out_path)
        n_bytes = out_path.stat().st_size
        print(f"[L66] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")
        saved.append(str(out_path.name))

    stamp_extraction(
        source_id=SOURCE_ID,
        url=ATLANTIC_URL,
        out_path=out_dir / saved[0],
        n_bytes=(out_dir / saved[0]).stat().st_size,
        md5=None,
        notes=f"HURDAT2 best-track database. Basins: {saved}. "
              f"Atlantic 1851-2025; Pacific 1949-2025 (post-season). "
              f"Filename changes annually; verify at nhc.noaa.gov/data/#hurdat.",
    )
    return out_dir / saved[0]


if __name__ == "__main__":
    basin_arg = sys.argv[1] if len(sys.argv) > 1 else "atlantic"
    main(basin=basin_arg)