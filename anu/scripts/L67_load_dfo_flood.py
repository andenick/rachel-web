# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L67 -- Load DFO Flood Observatory global flood archive (Zenodo CSV).

Source: Dartmouth Flood Observatory, D092
URL:   https://zenodo.org/records/19288171/files/Global_Flood_Records.csv

v0.9.0: 5,513 flood records (Jan 1985 - Dec 2023). CSV on Zenodo.
Each row is a major flood event with location, dates, severity, impacts.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "DFO_FLOOD"

DFO_CSV_URL = (
    "https://zenodo.org/records/19288171/files/"
    "Global_Flood_Records.csv"
)


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "dfo_flood"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"Global_Flood_Records_{date_tag}.csv"

    print(f"[L67] GET {DFO_CSV_URL}")
    raw = http_get_bytes(DFO_CSV_URL)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L67] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=DFO_CSV_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=src.notes,
    )
    return out_path


if __name__ == "__main__":
    main()