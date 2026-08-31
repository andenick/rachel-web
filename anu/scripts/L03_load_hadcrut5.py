# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L03 - Load HadCRUT5 (Met Office Hadley Centre + UEA CRU combined land+ocean
monthly global temperature anomaly).

Source: HadCRUT5 - Met Office / UEA CRU, Open Government Licence.
URL (current): https://www.metoffice.gov.uk/hadobs/hadcrut5/data/HadCRUT.5.1.0.0/analysis/diagnostics/HadCRUT.5.1.0.0.analysis.summary_series.global.monthly.csv

Note: utils/sources.py registry still points at v5.0.2.0 (now marked
"previous version" by Met Office). Verified 2026-05-24 via WebSearch that
the current release is HadCRUT.5.1.0.0; URL is overridden here rather than
mutating the registry, to keep the version bump localized to this loader.
Update sources.py once the registry is reviewed.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils import auth  # noqa: F401  (loads credential env vars when authenticated sources run)
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "HADCRUT5"

# Override the registry URL: sources.py has v5.0.2.0 (superseded). Met Office
# currently publishes v5.1.0.0 as the active release (verified 2026-05-24).
CURRENT_URL = (
    "https://www.metoffice.gov.uk/hadobs/hadcrut5/data/HadCRUT.5.1.0.0/"
    "analysis/diagnostics/"
    "HadCRUT.5.1.0.0.analysis.summary_series.global.monthly.csv"
)


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    url = CURRENT_URL  # override registry; see module docstring
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "hadcrut5"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")
    out_path = out_dir / f"HadCRUT5_global_monthly_{date_tag}.csv"

    print(f"[L03] GET {url}")
    raw = http_get_bytes(url)
    out_path.write_bytes(raw)
    md5 = md5_of_file(out_path)
    n_bytes = out_path.stat().st_size
    print(f"[L03] saved {out_path}  ({n_bytes:,} bytes, md5={md5[:8]}...)")

    notes = (
        (src.notes + " | " if src.notes else "")
        + "URL overridden in L03 to HadCRUT.5.1.0.0 (registry still on 5.0.2.0)."
    )
    stamp_extraction(
        source_id=SOURCE_ID,
        url=url,
        out_path=out_path,
        n_bytes=n_bytes,
        md5=md5,
        notes=notes,
    )
    return out_path


if __name__ == "__main__":
    main()
