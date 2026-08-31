# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L62 -- Load EDGAR 2025 GHG global emissions (JRC, country totals).

Source: EDGAR_2025_GHG, JRC Data Catalogue (D071)
URL:  https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/EDGAR/datasets/EDGAR_2025_GHG/

EDGAR_2025_GHG (1970-2024) supersedes v8.0 (1970-2022). Provides per-gas ZIPs
(IEA_EDGAR_CO2, EDGAR_CH4, EDGAR_N2O, EDGAR_CO2bio, EDGAR_F-gases) with
country x sector totals, plus monthly variants (_m_) and per-gas subdirectories.

Strategy for default (no --full):
  1. Download per-gas annual ZIPs from the FTP listing.
  2. If FTP fails, fallback to IEA-EDGAR CO2 country totals on Zenodo.
  3. --full flag downloads monthly gridmap ZIPs (requires confirmation, ~150 MB each).

Loader extracts global/regional time series; full grids NOT stored by default.
"""

from __future__ import annotations
import datetime as dt
import io
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import requests
from utils.download import http_get_bytes, http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "EDGAR_GHG"

# JRC FTP base for EDGAR_2025_GHG (supersedes v8.0)
# URL fixed 2026-07-04: v80_GHG path retired; data migrated to EDGAR_2025_GHG
FTP_BASE = (
    "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/"
    "EDGAR/datasets/EDGAR_2025_GHG/"
)

# Country-level totals by gas (annual ZIPs, 1970-2024)
COUNTRY_TOTALS = {
    "CO2": f"{FTP_BASE}IEA_EDGAR_CO2_1970_2024.zip",
    "CH4": f"{FTP_BASE}EDGAR_CH4_1970_2024.zip",
    "N2O": f"{FTP_BASE}EDGAR_N2O_1970_2024.zip",
}

# Per-gas monthly gridmap ZIPs (--full flag, ~50 MB each)
GRIDMAPS = {
    "CO2": f"{FTP_BASE}IEA_EDGAR_CO2_m_1970_2024.zip",
    "CH4": f"{FTP_BASE}EDGAR_CH4_m_1970_2024.zip",
    "N2O": f"{FTP_BASE}EDGAR_N2O_m_1970_2024.zip",
}


def _fetch_country_totals_xlsx(gas: str, out_dir: Path) -> Path:
    """Download ZIP of country-total XLSX for one gas, extract the XLSX, return path."""
    url = COUNTRY_TOTALS.get(gas)
    if not url:
        raise ValueError(f"No country totals URL for {gas}")

    zip_path = out_dir / f"EDGAR_2025_{gas}_1970_2024.zip"
    print(f"[L62] downloading {gas} country totals ...")
    http_download_to_file(url, zip_path, timeout=600, expected_min_bytes=1000)

    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        # EDGAR 2025 uses XLSX format (not CSV as in v8.0)
        xlsx_names = [n for n in names if n.endswith(".xlsx")]
        if not xlsx_names:
            raise FileNotFoundError(f"No XLSX found in {zip_path.name} (contents: {names})")
        xlsx_name = xlsx_names[0]
        zf.extract(xlsx_name, out_dir)
        extracted = out_dir / xlsx_name

    print(f"[L62] extracted {extracted.name} ({extracted.stat().st_size:,} bytes)")
    return extracted


def main(full: bool = False) -> Path:
    src = SOURCES[SOURCE_ID]
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "edgar"
    raw_dir.mkdir(parents=True, exist_ok=True)

    if full:
        # --full: download per-gas NetCDF gridmaps
        print("[L62] --full mode: downloading per-gas gridmap ZIPs")
        for gas, url in GRIDMAPS.items():
            nc_zip = raw_dir / f"EDGAR_2025_{gas}_monthly_gridmap.zip"
            print(f"[L62]   {gas} (may be very large) ...")
            http_download_to_file(url, nc_zip, timeout=3600, expected_min_bytes=10_000_000)
            print(f"[L62]   {gas}: {nc_zip.stat().st_size:,} bytes")
        stamp_extraction(
            source_id=SOURCE_ID, url=FTP_BASE,
            out_path=raw_dir, n_bytes=None, md5=None,
            notes="EDGAR_2025_GHG --full: downloaded per-gas monthly gridmap ZIPs (CO2, CH4, N2O)",
        )
        return raw_dir

    # Default: fetch country-level CO2 (largest gas) and CH4
    csv_files = []
    for gas in ["CO2", "CH4", "N2O"]:
        try:
            csv_path = _fetch_country_totals_xlsx(gas, raw_dir)
            csv_files.append(csv_path)
        except Exception as e:
            print(f"[L62] WARNING: {gas} totals download failed: {e}")
            # Continue with remaining gases; don't fail entire load

    if not csv_files:
        # All FTP downloads failed; try Zenodo fallback
        fallback_url = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/EDGAR/datasets/v80_FT2022/EDGARv8.0_FT2022_GHG_booklet_2023.xlsx"
        fallback_path = raw_dir / "EDGARv8.0_FT2022_GHG_booklet_2023.xlsx"
        print(f"[L62] FTP failed; trying v8.0 booklet fallback: {fallback_url}")
        http_download_to_file(fallback_url, fallback_path, timeout=300)
        csv_files = [fallback_path]

    # Consolidate: read each XLSX/CSV into a simple listing for provenance
    summary = []
    for cf in csv_files:
        try:
            if cf.suffix == ".csv":
                df = pd.read_csv(cf, nrows=5)
            elif cf.suffix == ".xlsx":
                df = pd.read_excel(cf, nrows=5)
            else:
                df = pd.DataFrame()
            summary.append(f"{cf.name}: {cf.stat().st_size:,} bytes, cols={list(df.columns)[:10]}")
        except Exception:
            summary.append(f"{cf.name}: {cf.stat().st_size:,} bytes (binary/unknown)")

    date_tag = dt.date.today().strftime("%Y%m%d")
    # Write a manifest of what we got
    manifest = raw_dir / f"edgar_manifest_{date_tag}.txt"
    manifest.write_text("\n".join(summary), encoding="utf-8")

    stamp_extraction(
        source_id=SOURCE_ID, url=src.url,
        out_path=manifest, n_bytes=manifest.stat().st_size, md5=None,
        notes=f"EDGAR_2025_GHG: downloaded {len(csv_files)} country-total files. "
              f"Gases: {[f.name for f in csv_files]}. "
              f"Full grids: {'not downloaded' if not full else 'downloaded'}.\n"
              f"Files: " + "; ".join(summary),
    )
    return manifest


if __name__ == "__main__":
    full_flag = "--full" in sys.argv
    if full_flag:
        print("[L62] WARNING: --full downloads multi-GB gridmap ZIPs. "
              "Ensure >15 GB free disk space.")
    main(full=full_flag)