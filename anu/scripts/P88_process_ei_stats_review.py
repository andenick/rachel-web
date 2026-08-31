# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P88 — Process Energy Institute Statistical Review (via OWID proxy).

Source: EI_STATS_REVIEW — energyinst.org (CloudFront-bot-blocked)
PROXY: OWID_ENERGY — owid-energy-data.csv (loaded by L80, processed by P80)

The Energy Institute Statistical Review of World Energy (formerly BP Statistical
Review, 1952-present) is mirrored by OWID's ETL pipeline. Since the direct XLSX
is blocked by CloudFront, this processor references the already-processed OWID
energy parquet as the canonical data source.

This is a metadata-only processor — it stamps provenance and documents the
proxy relationship. The actual data lives in owid_energy.parquet (P80).
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import stamp_processed


SOURCE_ID = "EI_STATS_REVIEW"
PROXY_SOURCE_ID = "OWID_ENERGY"
SERIES_ID = "ei_stats_review"
PROXY_SERIES_ID = "owid_energy"


def main() -> Path | None:
    # Check that OWID energy data is processed
    proxy_path = (Path(__file__).resolve().parent.parent /
                  "data" / "processed" / f"{PROXY_SERIES_ID}.parquet")

    if not proxy_path.exists():
        print("[P88] DEFERRED — OWID energy proxy data not yet processed.")
        print("[P88] Energy Institute Statistical Review is CloudFront-bot-blocked.")
        print("[P88] Using OWID energy dataset as proxy.")
        print("[P88] Run L80 (OWID_ENERGY) then P80 (owid_energy) first.")
        return None

    df = pd.read_parquet(proxy_path)
    print(f"[P88] Energy Institute Statistical Review — PROXY VIA OWID")
    print(f"[P88] OWID energy data: {len(df):,} rows loaded from {proxy_path}")
    print(f"[P88] EI direct XLSX: CloudFront-bot-blocked (curl returns 403).")
    print(f"[P88] OWID ETL pipeline mirrors the full Statistical Review dataset.")
    print(f"[P88] Columns: {list(df.columns)[:15]}...")

    # Write a symlink-like reference parquet (same data, different provenance)
    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P88] wrote proxy-reference {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID, PROXY_SOURCE_ID],
        in_paths=[proxy_path],
        out_path=out_path,
        n_rows=len(df),
        notes=(
            "Energy Institute Statistical Review (1952-present, formerly BP). "
            "CloudFront-bot-blocked for direct download. "
            "Using OWID energy-data GitHub mirror as proxy."
        ),
    )
    return out_path


if __name__ == "__main__":
    main()