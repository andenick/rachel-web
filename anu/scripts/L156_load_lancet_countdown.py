# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L156 -- Load Lancet Countdown on Health and Climate Change indicators.

Source: The Lancet / University College London.
URL pattern: https://lancetcountdown.org/wp-content/uploads/2025/10/Indicator-X.X.X_...xlsx

Downloads several key indicator XLSX files from the 2025 report.
Files are individual Excel workbooks (~50-200 KB each).
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "LANCET_COUNTDOWN"

# Key indicator files from the 2025 Lancet Countdown report
INDICATOR_URLS = {
    "1.1.1_heat_mortality": (
        "https://lancetcountdown.org/wp-content/uploads/2025/10/"
        "Indicator-1.1.1_Attributable_Data-Download_2025-Lancet-Countdown-Report-1.xlsx"
    ),
    "1.1.5_heat_exposure": (
        "https://lancetcountdown.org/wp-content/uploads/2025/10/"
        "Indicator-1.1.5_Data-Download_2025-Lancet-Countdown-Report-1.xlsx"
    ),
    "1.4.2_food_security": (
        "https://lancetcountdown.org/wp-content/uploads/2025/10/"
        "Indicator-1.4.2_Data-Download_2025-Lancet-Countdown-Report-1.xlsx"
    ),
    "3.3.2_clean_energy": (
        "https://lancetcountdown.org/wp-content/uploads/2025/10/"
        "Indicator-3.3.2_Data-Download_2025-Lancet-Countdown-Report-1.xlsx"
    ),
}


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "lancet_countdown"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    saved = []
    for key, url in INDICATOR_URLS.items():
        fname = f"lancet_{key}_{date_tag}.xlsx"
        out_path = out_dir / fname
        print(f"[L156] GET {key}")
        try:
            http_download_to_file(url, out_path, timeout=120)
            md5 = md5_of_file(out_path)
            n_bytes = out_path.stat().st_size
            print(f"[L156]   saved {fname}  ({n_bytes:,} bytes, md5={md5[:8]}...)")
            saved.append(out_path)
        except Exception as exc:
            print(f"[L156]   WARNING: {key} failed ({exc}) -- continuing")

    if not saved:
        raise RuntimeError("[L156] No Lancet indicators downloaded")

    stamp_extraction(
        source_id=SOURCE_ID,
        url=src.url,
        out_path=saved[0],
        n_bytes=sum(p.stat().st_size for p in saved),
        md5=md5_of_file(saved[0]),
        notes=f"Downloaded {len(saved)} indicator files: {', '.join(p.name for p in saved)}",
    )
    return saved[0]


if __name__ == "__main__":
    main()