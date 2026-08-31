# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P108 — Process World Bank CCKP data (DEFERRED — Cloudflare-protected).

Source: WB_CCKP — climateknowledgeportal.worldbank.org
STATUS: Cloudflare anti-bot blocks all curl/requests (403).
        API access requires browser/Playwright with cookies.

This processor:
1. Checks if a manually-downloaded data file exists
2. If found: parses and outputs tidy country-climate parquet
3. If not found: prints deferral note with API documentation

CCKP data: country-level and sub-national climate projections from CMIP6.
Historical observations (CRU TS4) + future projections.
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "WB_CCKP"
SERIES_ID = "wb_cckp"


def _find_data_file() -> Path | None:
    """Look for manually-downloaded CCKP data file."""
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "wb_cckp"
    if not raw_dir.exists():
        return None
    for pattern in ["*.csv", "*.xlsx", "*.json", "cckp*.csv", "wb_climate*.csv"]:
        candidates = sorted(raw_dir.glob(pattern))
        # Filter out HTML and JSON note files by checking content type
        for c in candidates:
            if c.suffix in (".csv", ".xlsx"):
                return c
            if c.suffix == ".json" and c.stat().st_size > 10000:
                return c
    return None


def main() -> Path | None:
    data_path = _find_data_file()
    if data_path is None:
        print("[P108] DEFERRED — no data file found in data/raw/wb_cckp/")
        print("[P108] World Bank CCKP is Cloudflare-protected (curl/requests blocked).")
        print("[P108] API endpoints (all protected):")
        print("[P108]   /api/country/         — list of countries")
        print("[P108]   /api/climate-data/    — climate data by country")
        print("[P108]   /api/projection-data/ — projections by country/model/scenario")
        print("[P108]   /api/historical-data/ — historical observations")
        print("[P108] To obtain data: use Playwright to access API with browser cookies,")
        print("[P108]   or use the interactive download tool at /download-data.")
        print("[P108] Save output to data/raw/wb_cckp/ and re-run P108.")
        return None

    print(f"[P108] reading {data_path.name}")
    if data_path.suffix == ".xlsx":
        df = pd.read_excel(data_path)
    elif data_path.suffix == ".json":
        df = pd.read_json(data_path)
    else:
        df = pd.read_csv(data_path)
    print(f"[P108] parsed {len(df):,} rows")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P108] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[data_path],
        out_path=out_path,
        n_rows=len(df),
        notes="World Bank CCKP — country-level CMIP6 projections. Browser download required (Cloudflare).",
    )
    return out_path


if __name__ == "__main__":
    main()