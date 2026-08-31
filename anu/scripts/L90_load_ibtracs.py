# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L90 — Load IBTrACS v4 (International Best Track Archive for Climate Stewardship)."""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

SOURCE_ID = "IBTRACS_ALL"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ibtracs"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"ibtracs_all_{dt.date.today().strftime('%Y%m%d')}.csv"
    print(f"[L90] GET {src.url}")
    http_download_to_file(src.url, out_path)
    md5 = md5_of_file(out_path)
    print(f"[L90] saved {out_path}  ({out_path.stat().st_size:,} bytes, md5={md5[:8]})")
    stamp_extraction(SOURCE_ID, src.url, out_path, n_bytes=out_path.stat().st_size, md5=md5,
                     notes=src.notes)
    return out_path


if __name__ == "__main__":
    main()
