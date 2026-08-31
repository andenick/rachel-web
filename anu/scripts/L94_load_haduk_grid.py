# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L94 -- Load UK Met Office HadUK-Grid v1.3.2.ceda monthly temperature.

Source: Met Office Hadley Centre Observations (HadOBS), via CEDA Archive.
URL: https://data.ceda.ac.uk/badc/ukmo-hadobs/data/insitu/MOHC/HadOBS/HadUK-Grid/v1.3.2.ceda/

Downloads UK 60km gridded monthly mean temperature (tas) NetCDF files.
v1.3.2 splits data into 142 individual yearly .nc files (1884-2025).
The loader fetches the CEDA JSON directory listing, downloads all yearly
files, and combines them with xarray.open_mfdataset().

CHANGE 2026-07-05: Complete rewrite for v1.3.2.ceda multi-file structure.
Previous single-file URL (v1.1.0.0) is dead. New approach:
  1. Fetch CEDA JSON listing (?json)
  2. Download all 142 yearly .nc files (~6.8 MB total)
  3. Combine with xarray.open_mfdataset() for downstream use
"""

from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import requests
from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "HADUK_GRID"

# CEDA archive base for v1.3.2.ceda 60km monthly tas
CEDA_BASE = (
    "https://data.ceda.ac.uk/badc/ukmo-hadobs/data/insitu/MOHC/"
    "HadOBS/HadUK-Grid/v1.3.2.ceda/60km/tas/mon/v20260512/"
)
CEDA_JSON = CEDA_BASE + "?json"

# Max files to download (0 = all).  Set to a small number for testing.
MAX_FILES = 0  # 0 = download all 142 files


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "haduk_grid"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # ------------------------------------------------------------------
    # 1. Fetch JSON directory listing
    # ------------------------------------------------------------------
    print(f"[L94] GET {CEDA_JSON}")
    s = requests.Session()
    s.headers["User-Agent"] = "Rachel-AnuData/2.0 (climate data aggregator)"
    r = s.get(CEDA_JSON, timeout=30)
    r.raise_for_status()
    listing = r.json()

    nc_items = [item for item in listing.get("items", [])
                if item.get("ext") == ".nc" and item.get("type") == "file"]
    print(f"[L94] Found {len(nc_items)} yearly .nc files in CEDA listing")

    if MAX_FILES > 0:
        # Sample: take every Nth file to cover date range evenly
        step = max(1, len(nc_items) // MAX_FILES)
        nc_items = nc_items[::step][:MAX_FILES]
        print(f"[L94] Sampling {len(nc_items)} files (MAX_FILES={MAX_FILES})")

    # ------------------------------------------------------------------
    # 2. Download all yearly .nc files
    # ------------------------------------------------------------------
    downloaded: list[Path] = []
    skipped: int = 0
    total_bytes = 0

    for item in nc_items:
        fname = item["name"]
        out_path = out_dir / fname
        file_url = CEDA_BASE + fname

        # Skip if already downloaded and size matches (and is not an HTML login page)
        if out_path.exists():
            existing = out_path.stat().st_size
            if existing == item.get("size", 0):
                print(f"[L94]   SKIP {fname} (already present, {existing:,} bytes)")
                downloaded.append(out_path)
                total_bytes += existing
                skipped += 1
                continue
            elif existing < 10000:
                # Likely an HTML login page from previous failed attempt — remove and retry
                print(f"[L94]   STALE {fname} ({existing} bytes, likely HTML login) — removing")
                out_path.unlink()

        print(f"[L94]   GET  {fname}  ({item['size']:,} bytes) ...", end=" ", flush=True)
        try:
            http_download_to_file(file_url, out_path, timeout=300)
            actual_size = out_path.stat().st_size
            # Check for CEDA login redirect (HTML instead of NetCDF)
            if actual_size < 10000:
                with open(out_path, "rb") as fh:
                    head = fh.read(200)
                if b"<!DOCTYPE html>" in head or b"<html" in head:
                    print(f"AUTH REQUIRED (got HTML login, {actual_size} bytes)")
                    out_path.unlink()
                    continue
            total_bytes += actual_size
            downloaded.append(out_path)
            print(f"OK ({actual_size:,} bytes)")
        except Exception as e:
            print(f"FAIL: {e}")
            # Continue with remaining files rather than aborting completely

    print(f"[L94] Downloaded {len(downloaded)} files "
          f"({skipped} already cached), {total_bytes:,} bytes total")

    if not downloaded:
        print("\n[L94] =======================================================")
        print("[L94] ALL DOWNLOADS FAILED — CEDA authentication required.")
        print("[L94]")
        print("[L94] To download HadUK-Grid data:")
        print("[L94]   1. Register at https://data.ceda.ac.uk/")
        print("[L94]   2. Visit: https://data.ceda.ac.uk/badc/ukmo-hadobs/")
        print("[L94]      data/insitu/MOHC/HadOBS/HadUK-Grid/v1.3.2.ceda/")
        print("[L94]      60km/tas/mon/v20260512/")
        print("[L94]   3. Download all tas_hadukgrid_uk_60km_mon_*.nc files")
        print("[L94]   4. Place them in data/raw/haduk_grid/")
        print("[L94]   5. Re-run: python L94_load_haduk_grid.py")
        print("[L94] =======================================================\n")
        raise RuntimeError(
            "HadUK-Grid requires CEDA account authentication. "
            "See instructions above or https://data.ceda.ac.uk/"
        )

    # ------------------------------------------------------------------
    # 3. Write manifest
    # ------------------------------------------------------------------
    manifest = out_dir / f"haduk_grid_manifest_{date_tag}.txt"
    lines = [
        f"HadUK-Grid v1.3.2.ceda 60km monthly tas — {date_tag}",
        f"Source: {CEDA_BASE}",
        f"Files: {len(downloaded)} yearly .nc files, {total_bytes:,} bytes total",
        "",
    ]
    for p in sorted(downloaded):
        lines.append(f"  {p.name}  ({p.stat().st_size:,} bytes)")
    manifest.write_text("\n".join(lines), encoding="utf-8")

    # ------------------------------------------------------------------
    # 4. Combine with xarray (optional validation)
    # ------------------------------------------------------------------
    try:
        import xarray as xr
        print(f"[L94] Combining {len(downloaded)} files with xarray.open_mfdataset() ...")
        ds = xr.open_mfdataset(
            [str(p) for p in sorted(downloaded)],
            combine="by_coords",
            chunks={"time": 12},  # ~1 year per chunk
        )
        print(f"[L94] Combined dataset: {ds}")
        ds.close()
    except ImportError:
        print("[L94] xarray not installed — skipping combine check")
    except Exception as e:
        print(f"[L94] WARNING: xarray combine failed (non-fatal): {e}")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=CEDA_BASE,
        out_path=manifest,
        n_bytes=total_bytes,
        md5=None,
        notes=(
            f"HadUK-Grid v1.3.2.ceda 60km monthly tas — {len(downloaded)} yearly .nc files "
            f"({1884}-2025), {total_bytes:,} bytes. Multi-file structure; combine with "
            f"xarray.open_mfdataset(). Previous single-file URL (v1.1.0.0) is dead. "
            f"Source: CEDA Archive ({CEDA_BASE}). "
            + (src.notes if src.notes else "")
        ),
    )
    return manifest


if __name__ == "__main__":
    main()