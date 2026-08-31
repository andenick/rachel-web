# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L83 — Load IPCC AR6 Scenario Database (Zenodo CSV snapshot).

Source: AR6_SCENARIOS — Zenodo record 7197970
URL: https://zenodo.org/records/7197970/files/ar6_snapshot_20220915.csv?download=1
Format: CSV (~500 MB, compressed)
Data: Quantitative model-based pathways underpinning AR6 WGIII.
Hundreds of scenarios: emissions, energy, land use, climate outcomes.

Direct Zenodo download — no registration required for the snapshot.
IIASA Scenario Explorer (data.ece.iiasa.ac.at/ar6/) requires registration.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "AR6_SCENARIOS"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ar6_scenarios"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"ar6_snapshot_{date_tag}.csv"

    print(f"[L83] GET {src.url}")
    print("[L83] AR6 Scenario Database Zenodo snapshot (~500 MB, streaming download...)")
    http_download_to_file(
        url=src.url,
        out_path=out_path,
        timeout=600,  # big file — give it time
        expected_min_bytes=10_000_000,  # sanity: at least 10 MB
    )
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L83] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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