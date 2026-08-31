# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L78 — Load IMF Fossil Fuel Subsidies Database (XLSB binary workbook).

Source: IMF_SUBSIDIES — IMF direct download
URL: https://www.imf.org/-/media/Files/Topics/energy-subsidies/imffossilfuelsubsidiesdata.xlsb
Format: XLSB (Excel binary workbook), ~10 MB
Covers: explicit + implicit subsidies for 170 countries by fuel type.

IMPORTANT: HEAD requests get 403. Must use GET with browser UA + allow_redirects.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401
from utils.download import _make_session, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "IMF_SUBSIDIES"


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "imf_subsidies"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"imf_fossil_fuel_subsidies_{date_tag}.xlsb"

    print(f"[L78] GET {src.url}")
    # IMF blocks browser UAs but allows programmatic ones; default session works
    s = _make_session()
    r = s.get(src.url, timeout=120, allow_redirects=True)
    r.raise_for_status()
    raw = r.content

    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L78] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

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