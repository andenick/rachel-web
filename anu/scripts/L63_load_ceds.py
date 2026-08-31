# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L63 -- Load CEDS global emissions inventory (Zenodo ZIP).

Source: CEDS v2025-03-18 (PNNL/JGCRI), XD01
URL:   https://zenodo.org/records/15059443

CEDS provides country x sector x fuel emissions for BC, CO, CO2, CH4, N2O,
NH3, NMVOC, NOx, OC, SO2 from 1750-2023.

The Zenodo record holds an aggregate ZIP (~63 MB) containing multiple CSVs.
URL fixed 2026-07-04: record moved from 15059442 -> 15059443; direct CSV
replaced by CEDS_v_2025_03_18_aggregate.zip bundle.
"""

from __future__ import annotations
import datetime as dt
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "CEDS"

# Zenodo record 15059443 (supersedes 15059442; file format changed to ZIP bundle)
CEDS_ZIP_URL = (
    "https://zenodo.org/records/15059443/files/"
    "CEDS_v_2025_03_18_aggregate.zip"
)


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "ceds"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    zip_path = out_dir / f"ceds_aggregate_v2025_03_18_{date_tag}.zip"

    print(f"[L63] GET {CEDS_ZIP_URL}")
    http_download_to_file(
        CEDS_ZIP_URL, zip_path,
        timeout=600,
        expected_min_bytes=1_000_000,
    )
    print(f"[L63] downloaded {zip_path.name} ({zip_path.stat().st_size:,} bytes)")

    # Extract CSV files from the aggregate ZIP
    extracted = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        all_names = zf.namelist()
        csv_names = [n for n in all_names if n.endswith(".csv")]
        if not csv_names:
            raise FileNotFoundError(
                f"No CSV found in ZIP (contents: {all_names[:20]})"
            )
        print(f"[L63] ZIP contains {len(csv_names)} CSV(s): {csv_names}")
        for name in csv_names:
            zf.extract(name, out_dir)
            extracted.append(out_dir / name)
            print(f"[L63]   extracted: {name} "
                  f"({(out_dir / name).stat().st_size:,} bytes)")

    out_path = extracted[0]
    md5 = md5_of_file(out_path)
    n_bytes = sum(p.stat().st_size for p in extracted)
    print(f"[L63] saved {len(extracted)} file(s), {n_bytes:,} bytes total, "
          f"md5={md5[:8]}...")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=CEDS_ZIP_URL,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=src.notes,
    )
    return out_path


if __name__ == "__main__":
    main()