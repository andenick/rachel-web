# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L45 -- Load Cowtan & Way v2 Kriging-Infilled HadCRUT4 temperature.

Source: Cowtan & Way, Univ. York, academic.
URL: https://www-users.york.ac.uk/~kdc3/papers/coverage2013/had4_krig_v2_0_0.txt

Format: 5-column space-delimited TXT, ~84 KB, 1850-2018 (static).
Columns: decimal_year, anomaly, coverage_unc, ensemble_unc, combined_unc
  The decimal year encodes month: 1850.042 = Jan, 1850.125 = Feb, ..., 1850.958 = Dec.

Wishlist ID: N09 (NEW -- not in v1 wishlist; method reference for infilled records)
Study: STUDY_01_GLOBAL_TEMPERATURE (method reference)
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "COWTAN_WAY"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "cowtan_way"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"had4_krig_v2_0_0_{date_tag}.txt"

    print(f"[L45] GET {src.url}")
    raw = http_get_bytes(src.url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L45] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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