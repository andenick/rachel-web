# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L70 -- Load NOAA SPC severe storm reports (tornado CSV).

Source: NOAA Storm Prediction Center, D093
URL:   https://www.spc.noaa.gov/wcm/data/1950-2024_actual_tornadoes.csv

US tornado reports (1950-2024) with lat/lon, F/EF-scale, injuries,
fatalities, and property/crop loss estimates. Hail and wind reports
also available with --all flag.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "SPC_STORMS"

TORNADO_URL = (
    "https://www.spc.noaa.gov/wcm/data/"
    "1950-2024_actual_tornadoes.csv"
)

# Additional datasets
EXTRA_URLS = {
    "hail": (
        "https://www.spc.noaa.gov/wcm/data/"
        "1955-2024_actual_hail.csv"
    ),
    "wind": (
        "https://www.spc.noaa.gov/wcm/data/"
        "1955-2024_actual_wind.csv"
    ),
}


def main(all_reports: bool = False) -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "spc_storms"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Always fetch tornado data
    out_path = out_dir / f"tornadoes_1950_2024_{date_tag}.csv"
    print(f"[L70] GET {TORNADO_URL}")
    raw = http_get_bytes(TORNADO_URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L70] saved tornado CSV: {n_bytes:,} bytes, md5={md5[:8]}...")

    extra_downloaded = []
    if all_reports:
        for label, url in EXTRA_URLS.items():
            extra_path = out_dir / f"{label}_1955_2024_{date_tag}.csv"
            try:
                print(f"[L70] GET {url}")
                raw_e = http_get_bytes(url)
                extra_path.write_bytes(raw_e)
                extra_downloaded.append(label)
                print(f"[L70]   {label}: {extra_path.stat().st_size:,} bytes")
            except Exception as e:
                print(f"[L70] WARNING: {label} download failed: {e}")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=TORNADO_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=(
            f"NOAA SPC tornado 1950-2024. "
            f"Extra: {extra_downloaded if extra_downloaded else 'none'}. "
            + src.notes
        ),
    )
    return out_path


if __name__ == "__main__":
    all_flag = "--all" in sys.argv
    main(all_reports=all_flag)