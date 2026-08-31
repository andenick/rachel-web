# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L122 — Load Net Zero Tracker country pledges (via OWID mirror)."""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "NET_ZERO_TRACKER_OWID"
URL = "https://ourworldindata.org/grapher/net-zero-target-set.csv?v=1&csvType=full&useColumnShortNames=false"


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "net_zero_tracker"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"net_zero_target_set_{dt.date.today().strftime('%Y%m%d')}.csv"
    print(f"[L122] GET {URL}")
    raw = http_get_bytes(URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    print(f"[L122] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, URL, out_path, n_bytes=out_path.stat().st_size, md5=md5,
                     notes="Net Zero Tracker country status via OWID grapher CSV mirror")
    return out_path


if __name__ == "__main__":
    main()
