# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L34 — Load RAPID-MOCHA AMOC transport time series at 26.5 deg N.

Source: RAPID-MOCHA project (rapid.ac.uk)
STATUS 2026-07: UNAVAILABLE — rapid.ac.uk now email-walls the download.
  Manual download from: https://rapid.ac.uk/data/data-download
  Place file as: data/raw/rapid_amoc/moc_transports_12hrly.csv
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "RAPID_AMOC"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "rapid_amoc"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Check for manually downloaded file
    candidates = sorted(out_dir.glob("moc_transports*.csv"))
    if candidates:
        out_path = candidates[-1]
        n_bytes = out_path.stat().st_size
        print(f"[L34] USING MANUAL DOWNLOAD: {out_path}  ({n_bytes:,} bytes)")
    else:
        msg = (
            "[L34] UNAVAILABLE: rapid.ac.uk email-walled the download.\n"
            f"  Manual download: {src.url}\n"
            f"  Place file in: {out_dir}/\n"
            "  Expected filename: moc_transports_12hrly.csv"
        )
        print(msg)
        raise FileNotFoundError(msg)

    stamp_extraction(
        source_id=SOURCE_ID,
        url="MANUAL — https://rapid.ac.uk/data/data-download",
        out_path=out_path,
        n_bytes=n_bytes,
        md5=None,
        notes=src.notes,
    )
    return out_path


if __name__ == "__main__":
    main()