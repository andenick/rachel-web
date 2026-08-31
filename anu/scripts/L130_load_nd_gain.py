# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L130 — Load ND-GAIN country vulnerability + readiness index (ZIP)."""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "ND_GAIN"
URL = "https://gain-new.crc.nd.edu/assets/gain/files/resources-2026-23-00-11h22.zip"


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "nd_gain"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"ndgain_{dt.date.today().strftime('%Y%m%d')}.zip"
    print(f"[L130] GET {URL}")
    http_download_to_file(URL, out_path)
    md5 = md5_of_file(out_path)
    print(f"[L130] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, URL, out_path, n_bytes=out_path.stat().st_size, md5=md5,
                     notes="ND-GAIN country index: vulnerability + readiness, 2026-23 release")
    return out_path


if __name__ == "__main__":
    main()
