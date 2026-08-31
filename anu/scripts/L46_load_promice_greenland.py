# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L46 — Load PROMICE Greenland Ice Sheet Mass Balance (GEUS).

Source: Geological Survey of Denmark and Greenland (GEUS), PROMICE + GC-Net.
URL: https://doi.org/10.22008/FK2/OHI23Z (Dataverse repository)
      Direct: https://dataverse.geus.dk/api/access/datafile/107421 (MB_SMB_D_BMB_ann.csv)
Format: CSV
License: CC0 (public domain dedication)
DOI: 10.22008/FK2/OHI23Z
"""
from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

SOURCE_ID = "PROMICE_GREENLAND"

DATAVERSE_API = "https://dataverse.geus.dk/api/datasets/:persistentId/?persistentId=doi:10.22008/FK2/OHI23Z"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "promice"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Step 1: Get file listing from Dataverse API
    print(f"[L46] GET Dataverse API <- {DATAVERSE_API}")
    api_raw = http_get_bytes(DATAVERSE_API)
    api_data = json.loads(api_raw)
    files = api_data["data"]["latestVersion"]["files"]
    print(f"[L46] found {len(files)} files in Dataverse dataset")

    # Step 2: Download key CSV files
    # MB_SMB_D_BMB_ann.csv = annual mass balance (primary)
    # MB_SMB_D_BMB.csv = full time series with SMB, D, BMB
    key_files = {}
    for f in files:
        fname = f["dataFile"]["filename"]
        fid = f["dataFile"]["id"]
        fsize = f["dataFile"]["filesize"]
        if fname.endswith(".csv"):
            key_files[fname] = {
                "id": fid,
                "size": fsize,
                "url": f"https://dataverse.geus.dk/api/access/datafile/{fid}",
            }
            print(f"[L46]   {fname}  ({fsize/1024/1024:.1f} MB)  id={fid}")

    downloaded = []
    for fname, info in key_files.items():
        out_path = out_dir / fname.replace(".csv", f"_{date_tag}.csv")
        print(f"[L46] downloading {fname} ...")
        try:
            http_download_to_file(info["url"], out_path,
                                  expected_min_bytes=100, timeout=120)
            n_bytes = out_path.stat().st_size
            md5 = md5_of_file(out_path)
            print(f"[L46] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")
            downloaded.append(out_path)
            stamp_extraction(
                source_id=SOURCE_ID,
                url=info["url"],
                out_path=out_path,
                n_bytes=n_bytes,
                md5=md5,
                notes=f"PROMICE {fname}; CC0, GEUS Dataverse.",
            )
        except Exception as e:
            print(f"[L46] WARNING: {fname} download failed: {e}")

    if not downloaded:
        raise RuntimeError("No PROMICE files could be downloaded.")

    return downloaded[0]


if __name__ == "__main__":
    main()