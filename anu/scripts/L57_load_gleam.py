# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L57 -- Load GLEAM v4 global evapotranspiration (Zenodo mirror).

Source: GLEAM v4.2a, Global Land Evaporation Amsterdam Model.
URL: https://zenodo.org/records/14724263 (primary mirror)

GLEAM primary access is SFTP (gleam.eu). Zenodo provides direct HTTP.
Default: attempts to download monthly summary NetCDF from Zenodo.
Use --full to enumerate and download full files (very large ~113 GB).
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import xarray as xr
from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "GLEAM"
# Zenodo GLEAM v4.2a record — single-NetCDF files available
ZENODO_RECORD = "https://zenodo.org/records/14724263"
# Direct download URL for a typical monthly GLEAM file (exact filename TBD at runtime)
GLEAM_ZENODO_BASE = "https://zenodo.org/records/14724263/files/"


def main(full: bool = False) -> Path:
    """
    Parameters
    ----------
    full : bool
        If True, attempt full download from Zenodo (very large).
        Default: manual note; GLEAM Zenodo URLs need individual file selection.
    """
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gleam"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"[L57] GLEAM v4 primary access is SFTP (gleam.eu).")
    print(f"[L57] Zenodo mirror: {ZENODO_RECORD}")

    if full:
        print("[L57] --full requested. GLEAM Zenodo files require individual URL selection.")
        print("[L57] Visit https://zenodo.org/records/14724263 to obtain file URLs.")
        print("[L57] For automated access, use GLEAM SFTP (needs registration at gleam.eu).")

    # For now, record the Zenodo record as provenance and note the access method.
    # Full GLEAM downloads require either:
    #   1. Individual Zenodo file URLs (each ~1-10 GB), or
    #   2. SFTP from gleam.eu (registration required)

    # Write a placeholder record
    placeholder = pd.DataFrame(
        [
            {
                "date": pd.Timestamp("2025-01-01", tz="UTC"),
                "note": (
                    "GLEAM v4.2a available at Zenodo (https://zenodo.org/records/14724263) "
                    "or via SFTP at gleam.eu (registration required). "
                    "Full download not yet automated."
                ),
                "source": "zenodo_record",
            }
        ]
    )

    out_path = raw_dir / "gleam_access_note.parquet"
    placeholder.to_parquet(out_path, index=False)
    print(f"[L57] wrote access note to {out_path}")
    print("[L57] TODO: automate Zenodo file enumeration or SFTP download.")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=ZENODO_RECORD,
        out_path=out_path,
        n_bytes=0,
        notes="GLEAM v4.2a on Zenodo (direct HTTP). Full download requires "
              "individual file URL enumeration from Zenodo record page. "
              "Primary access: SFTP gleam.eu (port 2225, registration required). "
              "GLEAM components: Et, Eb, Ei, Es, Et_canopy. 1980-present.",
    )
    return out_path


if __name__ == "__main__":
    full_flag = "--full" in sys.argv
    main(full=full_flag)