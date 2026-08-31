# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L40 — Load NSIDC Sea Ice Index v4 daily extent (NH + SH)."""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "NSIDC_SEAICE_INDEX"
URL_NH = "https://noaadata.apps.nsidc.org/NOAA/G02135/north/daily/data/N_seaice_extent_daily_v4.0.csv"
URL_SH = "https://noaadata.apps.nsidc.org/NOAA/G02135/south/daily/data/S_seaice_extent_daily_v4.0.csv"


def _save(url: str, out_path: Path):
    raw = http_get_bytes(url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    print(f"[L40] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, url, out_path, n_bytes=out_path.stat().st_size, md5=md5)


def main():
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "nsidc_seaice"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = dt.date.today().strftime("%Y%m%d")
    _save(URL_NH, out_dir / f"N_seaice_extent_daily_v4_{tag}.csv")
    _save(URL_SH, out_dir / f"S_seaice_extent_daily_v4_{tag}.csv")


if __name__ == "__main__":
    main()
