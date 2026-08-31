# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P47 — Process Arctic ROOS metadata catalog into structured product index.

Input:  data/raw/arctic_roos/arctic_roos_catalog_*.json
Output: data/processed/arctic_roos_catalog.parquet

Schema:
    product_title      : str
    download_id        : str
    download_url       : str
    contributing_agency: str  (inferred from product title)
    data_accessible    : bool  (whether direct download is available)
    source_id, extracted_at, processed_at  (provenance stamps)

NOTE: Arctic ROOS data downloads require WordPress login. This processor
      indexes the available product catalog for reference. Actual data
      should be obtained from the contributing institutions directly.
"""

from __future__ import annotations
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "ARCTIC_ROOS"
SERIES_ID = "arctic_roos_catalog"

# Known contributing agencies to tag
AGENCY_TAGS = {
    "cersat": "CERSAT/Ifremer",
    "ifremer": "CERSAT/Ifremer",
    "ogs": "OGS",
    "awi": "AWI",
    "fmi": "FMI",
    "nersc": "NERSC",
    "met": "Met Norway",
    "dmi": "DMI",
}


def _find_raw_files(raw_dir: Path) -> list[Path]:
    candidates = sorted(raw_dir.glob("arctic_roos_catalog_*.json"))
    if not candidates:
        raise FileNotFoundError(f"No Arctic ROOS catalog in {raw_dir}; run L47 first.")
    return candidates


def main() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "arctic_roos"
    files = _find_raw_files(raw_dir)

    all_rows = []
    for fp in files:
        print(f"[P47] reading {fp.name} ...")
        with open(fp, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        auth_required = data.get("auth_required", True)
        products = data.get("available_products", [])

        for p in products:
            title = p.get("title", "Unknown")
            title_lower = title.lower()

            # Infer contributing agency
            agency = "Unknown"
            for key, name in AGENCY_TAGS.items():
                if key in title_lower:
                    agency = name
                    break

            all_rows.append({
                "product_title": title,
                "download_id": p.get("download_id", ""),
                "download_url": p.get("download_url", ""),
                "contributing_agency": agency,
                "data_accessible": not auth_required,
            })

    if not all_rows:
        print("[P47] no products found in catalog; writing empty file.")
        df = pd.DataFrame(columns=[
            "product_title", "download_id", "download_url",
            "contributing_agency", "data_accessible",
        ])
    else:
        df = pd.DataFrame(all_rows)
        df = df.drop_duplicates(subset=["download_id"]).reset_index(drop=True)
        print(f"[P47] indexed {len(df)} products "
              f"(agencies: {df['contributing_agency'].unique().tolist()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    col_order = ["product_title", "download_id", "download_url",
                 "contributing_agency", "data_accessible"]
    col_order += [c for c in df.columns if c not in col_order]
    df = df[col_order]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P47] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=files,
        out_path=out_path,
        n_rows=len(df),
        notes="Arctic ROOS product catalog index. Data gated behind WP login. "
              "Fetch from contributing institutions for direct access.",
    )
    return out_path


if __name__ == "__main__":
    main()