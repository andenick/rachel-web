# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P70 -- Process NOAA SPC severe storm reports into tidy parquet.

Input:  data/raw/spc_storms/tornadoes_1950_2024_*.csv
Output: data/processed/spc_tornadoes.parquet

Schema: per-tornado event with date, lat/lon, F/EF-scale, magnitude,
        injuries, fatalities, property/crop loss.

Hail and wind reports processed into separate tables when available.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "SPC_STORMS"
SERIES_ID = "spc_tornadoes"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "spc_storms"
    candidates = sorted(raw_dir.glob("tornadoes_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No SPC tornado file in {raw_dir}; run L70 first.")
    return candidates[-1]


def _parse_tornado_csv(path: Path) -> pd.DataFrame:
    """Parse SPC tornado CSV into structured dataframe.

    Columns (typical):
      om, yr, mo, dy, date, time, tz, st, stf, stn, mag, inj, fat, loss,
      closs, slat, slon, elat, elon, len, wid, ...
    """
    print(f"[P70] reading {path.name}")
    df = pd.read_csv(path, low_memory=False)

    # Normalize column names to lowercase
    df.columns = [c.strip().lower() for c in df.columns]

    # Build datetime
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    elif all(c in df.columns for c in ["yr", "mo", "dy"]):
        df["date"] = pd.to_datetime(
            df["yr"].astype(str).str.zfill(2) + "-" +
            df["mo"].astype(str).str.zfill(2) + "-" +
            df["dy"].astype(str).str.zfill(2),
            errors="coerce",
        )
    df["year"] = df["date"].dt.year if "date" in df.columns else df.get("yr")

    # Parse numeric columns
    for nc in ["mag", "inj", "fat", "loss", "closs", "len", "wid", "slat", "slon", "elat", "elon"]:
        if nc in df.columns:
            df[nc] = pd.to_numeric(df[nc], errors="coerce")

    # State name/lookup
    if "st" in df.columns and "stf" in df.columns:
        # st = 2-letter state, stf = FIPS
        pass

    df["source_label"] = "tornado"
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    df = _parse_tornado_csv(raw_path)

    n_events = len(df)
    n_years = df["year"].nunique() if "year" in df.columns else "?"

    # Summary
    print(f"[P70] processed: {n_events:,} tornadoes, {n_years} years")
    if "mag" in df.columns:
        ef3_plus = (df["mag"] >= 3).sum()
        print(f"[P70] EF3+ tornadoes: {ef3_plus:,} ({100*ef3_plus/n_events:.1f}%)")
    if "fat" in df.columns:
        total_fatalities = int(df["fat"].sum())
        print(f"[P70] total recorded fatalities: {total_fatalities:,}")
    if "inj" in df.columns:
        total_injuries = int(df["inj"].sum())
        print(f"[P70] total recorded injuries: {total_injuries:,}")

    # Seasonal summary (counts by year)
    if "year" in df.columns:
        seasonal = df.groupby("year").size().reset_index(name="n_tornadoes")
        recent = seasonal[seasonal["year"] >= 2000]
        print(f"[P70] avg annual tornadoes 2000-: {recent['n_tornadoes'].mean():.0f}")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P70] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="NOAA SPC tornado database 1950-2024. "
              "F/EF-scale, lat/lon, injuries, fatalities, property/crop loss. "
              "US-only severe weather reports.",
    )
    return out_path


if __name__ == "__main__":
    main()