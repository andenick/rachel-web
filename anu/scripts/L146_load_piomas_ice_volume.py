# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L146 — Load PIOMAS Arctic Sea Ice Volume and Thickness.

Source: Polar Science Center, University of Washington (APL-UW).
URL: https://psc.apl.uw.edu/wordpress/wp-content/uploads/schweiger/ice_volume/PIOMAS.vol.daily.1979.2026.Current.v2.1.dat.gz
Format: gzipped ASCII fixed-width (.dat.gz)
License: Open (academic citation requested)
DOI: None
"""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

SOURCE_ID = "PIOMAS_ICE_VOLUME"

PIOMAS_URLS = {
    "daily_volume": "https://psc.apl.uw.edu/wordpress/wp-content/uploads/schweiger/ice_volume/PIOMAS.vol.daily.1979.2026.Current.v2.1.dat.gz",
    "monthly_csv": "https://psc.apl.uw.edu/wordpress/wp-content/uploads/schweiger/ice_volume/PIOMAS.monthly.Current.v2.1.csv",
}


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "piomas"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    downloaded = []

    # 1. Daily volume (gzipped ASCII)
    url_daily = PIOMAS_URLS["daily_volume"]
    out_daily = out_dir / f"piomas_vol_daily_{date_tag}.dat.gz"
    print(f"[L146] GET daily volume <- {url_daily}")
    try:
        http_download_to_file(url_daily, out_daily, expected_min_bytes=100_000)
        n_bytes = out_daily.stat().st_size
        print(f"[L146] saved {out_daily}  ({n_bytes:,} bytes)")
        downloaded.append(out_daily)
        stamp_extraction(
            source_id=SOURCE_ID, url=url_daily, out_path=out_daily,
            n_bytes=n_bytes, md5=md5_of_file(out_daily),
            notes="PIOMAS v2.1 daily Arctic sea ice volume (10^3 km^3).",
        )
    except Exception as e:
        print(f"[L146] WARNING: daily volume download failed: {e}")

    # 2. Monthly CSV (convenience format)
    url_monthly = PIOMAS_URLS["monthly_csv"]
    out_monthly = out_dir / f"piomas_vol_monthly_{date_tag}.csv"
    print(f"[L146] GET monthly CSV <- {url_monthly}")
    try:
        http_download_to_file(url_monthly, out_monthly, expected_min_bytes=1_000)
        n_bytes = out_monthly.stat().st_size
        print(f"[L146] saved {out_monthly}  ({n_bytes:,} bytes)")
        downloaded.append(out_monthly)
        stamp_extraction(
            source_id=SOURCE_ID, url=url_monthly, out_path=out_monthly,
            n_bytes=n_bytes, md5=md5_of_file(out_monthly),
            notes="PIOMAS v2.1 monthly Arctic sea ice volume CSV.",
        )
    except Exception as e:
        print(f"[L146] WARNING: monthly CSV download failed: {e}")

    if not downloaded:
        raise RuntimeError("No PIOMAS files could be downloaded.")

    return downloaded[0]


if __name__ == "__main__":
    main()