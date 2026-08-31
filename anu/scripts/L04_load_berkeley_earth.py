# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L04 — Load Berkeley Earth Global Temperature (Land + Ocean, monthly).

Source: Berkeley Earth Land/Ocean Temperature Record, CC BY.
URL: https://berkeley-earth-temperature.s3.us-west-1.amazonaws.com/Global/Land_and_Ocean_complete.txt

URL verification (2026-05-24):
  - Registry URL (S3 us-west-1) returned HTTP 200, ~416 KB, text/plain. ACTIVE.
  - Alternate mirror http://berkeleyearth.lbl.gov/auto/Global/Land_and_Ocean_complete.txt
    was unreachable (ConnectTimeout). S3 bucket is canonical.

Note: the legacy Rachel pipeline already has Berkeley Earth data at
data/raw/berkeley_earth/. We deliberately
re-download here so AnuData carries its own provenance trail.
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


SOURCE_ID = "BERKELEY_EARTH"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "berkeley_earth"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"Land_and_Ocean_complete_{date_tag}.txt"

    print(f"[L04] GET {src.url}")
    raw = http_get_bytes(src.url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L04] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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
