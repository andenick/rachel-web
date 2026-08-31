# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P55 -- Process SPEI global mean drought index into tidy parquet.

Input:  data/raw/spei/speiNN_global_mean_monthly.parquet
Output: data/processed/spei_monthly.parquet

Schema:
    date                    : datetime64[ns, UTC] (month start)
    year                    : int
    month                   : int (1-12)
    spei_NN                 : float (standardized precip-evap index)
    source_id, extracted_at, processed_at  (provenance stamps)

SPEI values: negative = drier than normal, positive = wetter.
Classification: <= -2 extreme drought, -1.5 to -2 severe,
                -1 to -1.5 moderate, -0.5 to -1 mild.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "SPEI_GLOBAL"
SERIES_ID = "spei_monthly"
DEFAULT_SCALE = 12


def main(spei_scale: int = DEFAULT_SCALE) -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "spei"
    candidates = sorted(raw_dir.glob(f"spei{spei_scale:02d}_global_mean_monthly.parquet"))
    if not candidates:
        raise FileNotFoundError(
            f"No SPEI-{spei_scale} parquet in {raw_dir}; run L55 first."
        )
    raw_path = candidates[-1]

    print(f"[P55] reading {raw_path.name}")
    df = pd.read_parquet(raw_path)

    spei_col = f"spei_{spei_scale:02d}"
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df[spei_col] = pd.to_numeric(df[spei_col], errors="coerce")
    df = df.dropna(subset=[spei_col]).copy()

    print(f"[P55] processed {len(df):,} monthly SPEI-{spei_scale} rows "
          f"(range: {df['date'].min().date()} -> {df['date'].max().date()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])
    out = df[["date", "year", "month", spei_col,
              "source_id", "extracted_at", "processed_at"]]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P55] wrote {out_path}  ({len(out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(out),
        notes=f"SPEIbase v2.11, SPEI-{spei_scale} month timescale. "
              "Area-weighted global land mean at 0.5deg. 1901-2024. "
              "Negative = drier, positive = wetter. CRU TS 4.09 + Penman-Monteith PET.",
    )
    return out_path


if __name__ == "__main__":
    scale = DEFAULT_SCALE
    for arg in sys.argv[1:]:
        if arg.startswith("--spei_scale="):
            scale = int(arg.split("=")[1])
    main(spei_scale=scale)