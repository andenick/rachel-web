# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L51 -- Load NOAAGlobal Halocarbon monthly means (NOAA GML HATS).

Source: NOAA Global Monitoring Laboratory, Halocarbons and other
Atmospheric Trace Species (HATS) group.
URL: https://gml.noaa.gov/aftp/data/hats/

NOTE (2026-07-05): The AGAGE data portals (agage.mit.edu, NASA LaRC mirror
at www-air.larc.nasa.gov) are now JavaScript SPAs with no static file access.
The original gatech.edu AGAGE archive is permanently down.  NOAA GML HATS
provides equivalent halocarbon monthly-mean data (CFC-11, CFC-12, CFC-113,
SF6, CH3CCl3, CCl4, HCFCs, HFCs) from the combined global flask + in situ
network, which includes AGAGE stations.

Format: fixed-width TXT with header comments (lines starting with '#').
Each file has station-averaged monthly means since the 1970s/1980s.
License: NOAA data — public domain (US government).
Wishlist ID: D005  (now aliased to NOAA HATS)
Study: STUDY_02_ATMOSPHERIC_GHG (halocarbon section)
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes, http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "AGAGE"

# NOAA GML HATS base — combined global monthly means
HATS_BASE = "https://gml.noaa.gov/aftp/data/hats"

# Major halocarbon species with their NOAA HATS paths
# Each path has a monthly-mean data file (station-averaged)
# Paths verified against live NOAA GML HATS directory 2026-07-05
HATS_FILES: dict[str, str] = {
    # --- Combined global monthly means (confirmed paths) ---
    "CFC-11":    f"{HATS_BASE}/cfcs/cfc11/combined/HATS_global_F11.txt",
    "CFC-12":    f"{HATS_BASE}/cfcs/cfc12/combined/HATS_global_F12.txt",
    "CFC-113":   f"{HATS_BASE}/cfcs/cfc113/combined/HATS_global_F113.txt",
    "SF6":       f"{HATS_BASE}/sf6/combined/HATS_global_SF6.txt",
    "CCl4":      f"{HATS_BASE}/solvents/CCl4/combined/HATS_global_CCl4.txt",
    "CH3CCl3":   f"{HATS_BASE}/solvents/CH3CCl3/combined/HATS_global_MC.txt",
    # --- Flask monthly means (different path structure) ---
    "HCFC-22":   f"{HATS_BASE}/hcfcs/hcfc22/flasks/HCFC22_GCMS_flask.txt",
    "HCFC-141b": f"{HATS_BASE}/hcfcs/hcfc141b/HCFC141B_GCMS_flask.txt",
    "HCFC-142b": f"{HATS_BASE}/hcfcs/hcfc142b/flasks/HCFC142B_GCMS_flask.txt",
    # --- HFCs in root hfcs/ directory (flat naming) ---
    "HFC-32":    f"{HATS_BASE}/hfcs/HFC-32_M2_PR1_MS_flask.txt",
    "HFC-125":   f"{HATS_BASE}/hfcs/HFC-125_M2_PR1_MS_flask.txt",
    "HFC-134a":  f"{HATS_BASE}/hfcs/hfc134a_GCMS_flask.txt",
    "HFC-143a":  f"{HATS_BASE}/hfcs/HFC-143a_M2_PR1_MS_flask.txt",
    "HFC-152a":  f"{HATS_BASE}/hfcs/hf152a_GCMS_flask.txt",
}


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "agage"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    downloaded: list[str] = []
    failed: list[str] = []
    total_bytes = 0

    for species, url in HATS_FILES.items():
        safe_name = species.replace("-", "_").replace(" ", "_")
        out_path = out_dir / f"noaa_hats_{safe_name}_{date_tag}.txt"
        try:
            print(f"[L51] GET {species}: {url}")
            raw = http_get_bytes(url)
            out_path.write_bytes(raw)
            n_bytes = out_path.stat().st_size
            total_bytes += n_bytes
            downloaded.append(f"{species} ({n_bytes:,} bytes)")
            print(f"[L51]   saved {out_path.name}  ({n_bytes:,} bytes)")
        except Exception as e:
            print(f"[L51]   FAILED {species}: {e}")
            failed.append(species)
            # Write placeholder so downstream knows
            out_path.write_text(
                f"# NOAA HATS {species} — download failed\n"
                f"# URL: {url}\n# Error: {e}\n",
                encoding="utf-8",
            )

    if not downloaded and HATS_FILES:
        raise RuntimeError(
            "All NOAA HATS halocarbon downloads failed. "
            "Manual download from https://gml.noaa.gov/aftp/data/hats/ required."
        )

    # Write manifest
    manifest = out_dir / f"noaa_hats_manifest_{date_tag}.txt"
    lines = [f"NOAA GML HATS halocarbon data — {date_tag}",
             f"URL: {HATS_BASE}/", "",
             "Downloaded:"]
    lines.extend(f"  {d}" for d in downloaded)
    if failed:
        lines.append("")
        lines.append("Failed:")
        lines.extend(f"  {f}" for f in failed)
    lines.append("")
    lines.append(
        "NOTE: AGAGE portals (agage.mit.edu, NASA LaRC) are JavaScript SPAs "
        "with no static file access as of 2026-07. NOAA HATS provides "
        "equivalent halocarbon monthly means from the combined global network "
        "that includes AGAGE stations."
    )
    manifest.write_text("\n".join(lines), encoding="utf-8")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=HATS_BASE + "/",
        out_path=manifest,
        n_bytes=total_bytes,
        md5=None,
        notes=(
            f"NOAA GML HATS halocarbon data — {len(downloaded)}/{len(HATS_FILES)} species. "
            f"AGAGE portals (agage.mit.edu, NASA LaRC) are JavaScript SPAs with no static "
            f"file access as of 2026-07. NOAA HATS provides equivalent data from the "
            f"combined global network. Species: " + ", ".join(HATS_FILES.keys()) + ". "
            + (src.notes if src.notes else "")
        ),
    )
    print(f"[L51] Done. {len(downloaded)} species, {total_bytes:,} bytes total")
    return manifest


if __name__ == "__main__":
    main()