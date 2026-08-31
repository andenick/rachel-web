# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L21 — Load NASA Global Mean Sea Level indicator (PO.DAAC, Earthdata bearer)."""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "NASA_GMSL"
URL = "https://archive.podaac.earthdata.nasa.gov/podaac-ops-cumulus-protected/NASA_SSH_GMSL_INDICATOR/NASA_SSH_GMSL_INDICATOR.txt"


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "nasa_gmsl"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"gmsl_indicator_{dt.date.today().strftime('%Y%m%d')}.txt"
    print(f"[L21] GET {URL}  (Earthdata bearer)")
    raw = http_get_bytes(URL, headers=auth.earthdata_headers())
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    print(f"[L21] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, URL, out_path, n_bytes=out_path.stat().st_size, md5=md5,
                     notes="NASA-SSH GMSL indicator, PO.DAAC cumulus-protected, Earthdata token auth")
    return out_path


if __name__ == "__main__":
    main()
