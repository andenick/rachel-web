# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L65 -- Load NOAA CarbonTracker CT2022 regional flux totals (NetCDF).

Source: NOAA CarbonTracker CT2022, XD05
URL:   https://gml.noaa.gov/ccgg/carbontracker/CT2022/

CarbonTracker outputs 3x2 deg NetCDF gridded flux fields (~10GB+ for full
archive). Pre-computed ASCII text files (global_total_monthly.txt) were
removed from the NOAA FTP (2026-07-04 check). The smallest available summary
files are regionfluxes NetCDF files (75 KB - 14 MB).

URL fixed 2026-07-04: global_total_monthly.txt no longer served; text
summaries removed from NOAA FTP. Default now downloads regionfluxes_longterm.nc
(75 KB). Use --full to download monthly-region and annual NetCDF files.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "NOAA_CARBONTRACKER"

# Pre-computed global-total monthly TXT removed from NOAA FTP as of 2026-07-04.
# Now using regionfluxes NetCDF files as smallest available summaries.
# The old URL is preserved as deprecated for reference:
#   https://gml.noaa.gov/aftp/products/carbontracker/co2/CT2022/flux/global_total_monthly.txt
#   (returns 404)

FTP_PREFIX = "https://gml.noaa.gov/aftp/products/carbontracker/co2/CT2022/"

# Primary: regional flux totals, long-term means (smallest file, 75 KB)
REGIONFLUX_LONGTERM_URL = f"{FTP_PREFIX}regionfluxes/CT2022.regionfluxes_longterm.nc"

# Additional regional files (--full flag)
REGIONFLUX_EXTRAS = {
    "annual":  f"{FTP_PREFIX}regionfluxes/CT2022.regionfluxes_annual.nc",   # 1.2 MB
    "monthly": f"{FTP_PREFIX}regionfluxes/CT2022.regionfluxes_monthly.nc",  # 14 MB
}


def main(full: bool = False) -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "carbontracker"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Always fetch the regional long-term means (smallest file)
    out_path = out_dir / f"carbontracker_regionflux_longterm_{date_tag}.nc"
    print(f"[L65] GET {REGIONFLUX_LONGTERM_URL}")
    raw = http_get_bytes(REGIONFLUX_LONGTERM_URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L65] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    # Optionally fetch additional regional NetCDF files
    extras_downloaded = []
    if full:
        for label, url in REGIONFLUX_EXTRAS.items():
            extra_path = out_dir / f"carbontracker_regionflux_{label}_{date_tag}.nc"
            try:
                print(f"[L65] GET {url}")
                raw_e = http_get_bytes(url)
                extra_path.write_bytes(raw_e)
                extras_downloaded.append(label)
                print(f"[L65]   {label}: {extra_path.stat().st_size:,} bytes")
            except Exception as e:
                print(f"[L65] WARNING: {label} download failed: {e}")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=REGIONFLUX_LONGTERM_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=f"NOAA CarbonTracker CT2022 regional flux totals (NetCDF). "
              f"Text summaries removed from NOAA FTP (2026-07-04). "
              f"Extras: {extras_downloaded if extras_downloaded else 'longterm only'}.",
    )
    return out_path


if __name__ == "__main__":
    full_flag = "--full" in sys.argv
    main(full=full_flag)