# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L41 — Load OSI SAF Sea Ice Concentration (EUMETSAT OSI-450-a, CDR v3).

Source: EUMETSAT Ocean and Sea Ice Satellite Application Facility.
URL: Thredds catalog https://thredds.met.no/thredds/catalog/osisaf/met.no/ice/conc/
Format: NetCDF4 daily grids, NH + SH, 1979-01 to present.
License: EUMETSAT open data (free for all uses, cite).
"""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

SOURCE_ID = "OSI_SAF_SEAICE"

# Download a representative daily NetCDF file (NH, most recent available).
# The full archive is ~130 GB; for time-series construction P41 queries
# multiple files via OPeNDAP / local aggregation.
# Daily file pattern: ice_conc_{nh|sh}_polstere-100_multi_YYYYMMDD1200.nc

BASE = "https://thredds.met.no/thredds/fileServer/osisaf/met.no/ice/conc"


def _latest_available_date() -> str:
    """Return the most recent date for which a file is likely available.
    Heuristic: today minus 2 days (files have ~2-day lag).
    """
    d = dt.date.today() - dt.timedelta(days=2)
    return d.strftime("%Y/%m")


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    date_prefix = _latest_available_date()
    fname = f"ice_conc_nh_polstere-100_multi_{dt.date.today().strftime('%Y%m%d')}1200.nc"

    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "osi_saf"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # --- NH hemisphere ---
    nh_url = f"{BASE}/{date_prefix}/{fname}"
    nh_out = out_dir / f"ice_conc_nh_{date_tag}.nc"
    print(f"[L41] GET {nh_url}")
    try:
        http_download_to_file(nh_url, nh_out, expected_min_bytes=1_000_000)
    except Exception as e:
        # Try the day before if latest not yet available
        alt_date = dt.date.today() - dt.timedelta(days=3)
        alt_prefix = alt_date.strftime("%Y/%m")
        alt_fname = f"ice_conc_nh_polstere-100_multi_{alt_date.strftime('%Y%m%d')}1200.nc"
        nh_url = f"{BASE}/{alt_prefix}/{alt_fname}"
        print(f"[L41] retry GET {nh_url}")
        http_download_to_file(nh_url, nh_out, expected_min_bytes=1_000_000)

    nh_bytes = nh_out.stat().st_size
    nh_md5 = md5_of_file(nh_out)
    print(f"[L41] saved {nh_out}  ({nh_bytes:,} bytes, md5={nh_md5[:8]}...)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=nh_url,
        out_path=nh_out,
        n_bytes=nh_bytes,
        md5=nh_md5,
        notes=(
            "OSI SAF OSI-450-a NH sea ice concentration daily grid. "
            "Full archive at Thredds: 2008-2026 yearly dirs, daily files per month. "
            "See P41 for time-series extraction."
        ),
    )

    # --- SH hemisphere (best-effort) ---
    sh_fname = fname.replace("_nh_", "_sh_")
    sh_url = f"{BASE}/{date_prefix}/{sh_fname}"
    sh_out = out_dir / f"ice_conc_sh_{date_tag}.nc"
    print(f"[L41] GET {sh_url}")
    try:
        http_download_to_file(sh_url, sh_out, expected_min_bytes=1_000_000)
        sh_bytes = sh_out.stat().st_size
        sh_md5 = md5_of_file(sh_out)
        print(f"[L41] saved {sh_out}  ({sh_bytes:,} bytes, md5={sh_md5[:8]}...)")
        stamp_extraction(
            source_id=SOURCE_ID,
            url=sh_url,
            out_path=sh_out,
            n_bytes=sh_bytes,
            md5=sh_md5,
            notes="OSI SAF OSI-450-a SH sea ice concentration daily grid.",
        )
    except Exception as e:
        print(f"[L41] SH download skipped: {e}")

    return nh_out


if __name__ == "__main__":
    main()