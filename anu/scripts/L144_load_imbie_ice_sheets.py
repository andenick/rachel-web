# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L144 — Load IMBIE Ice Sheet Mass Balance datasets.

Source: IMBIE (Ice Sheet Mass Balance Inter-comparison Exercise).
URL: http://imbie.org/data-files/imbie_dataset-2018_07_23.xlsx (IMBIE 2018)
      http://imbie.org/wp-content/uploads/2012/11/imbie_dataset_greenland_dynamics-2020_02_28.xlsx (Greenland dynamics 2020)
Format: Excel (.xlsx) — the IMBIE 2021 dataset is not yet available as direct download;
         BAS repository times out from this network.
License: Open access (CC BY 4.0 for IMBIE 2021 via BAS)
DOI: 10.5285/77b64c55-7166-4a06-9def-2e400398e452 (IMBIE 2021, hosted at BAS)
"""
from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES

SOURCE_ID = "IMBIE_ICE_SHEETS"

# Primary: IMBIE 2018 Excel (reachable, most complete)
IMBIE_URLS = {
    "imbie2018": "http://imbie.org/data-files/imbie_dataset-2018_07_23.xlsx",
    "greenland_dynamics_2020": "http://imbie.org/wp-content/uploads/2012/11/imbie_dataset_greenland_dynamics-2020_02_28.xlsx",
}


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "imbie"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    downloaded: list[Path] = []

    for key, url in IMBIE_URLS.items():
        fname = f"{key}_{date_tag}.xlsx"
        out_path = out_dir / fname
        print(f"[L144] GET {key} <- {url}")
        try:
            http_download_to_file(url, out_path, expected_min_bytes=10_000)
        except Exception as e:
            print(f"[L144] WARNING: {key} download failed: {e}")
            continue

        n_bytes = out_path.stat().st_size
        md5 = md5_of_file(out_path)
        print(f"[L144] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")
        downloaded.append(out_path)

        stamp_extraction(
            source_id=SOURCE_ID,
            url=url,
            out_path=out_path,
            n_bytes=n_bytes,
            md5=md5,
            notes=f"IMBIE {key} dataset; mass balance intercomparison.",
        )

    if not downloaded:
        raise RuntimeError(
            "No IMBIE files could be downloaded. "
            "BAS repository (data.bas.ac.uk) times out from this network; "
            "consider manual download from https://imbie.org/data-downloads/ "
            f"or https://doi.org/{src.url.split('/')[-1]}"
        )

    return downloaded[0]


if __name__ == "__main__":
    main()