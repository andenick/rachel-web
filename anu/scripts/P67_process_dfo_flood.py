# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P67 -- Process DFO Flood Observatory global flood archive into tidy parquet.

Input:  data/raw/dfo_flood/Global_Flood_Records_*.csv
Output: data/processed/dfo_flood_events.parquet

Schema: event-level with country, date, severity, impacts, source provenance.

DFO flood records include: ID, country, main cause, start/end dates,
duration, severity class, area affected, displaced, deaths, damage.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "DFO_FLOOD"
SERIES_ID = "dfo_flood_events"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "dfo_flood"
    candidates = sorted(raw_dir.glob("Global_Flood_Records_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No DFO flood file in {raw_dir}; run L67 first.")
    return candidates[-1]


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P67] reading {raw_path.name} ({raw_path.stat().st_size:,} bytes)")

    df = pd.read_csv(raw_path, low_memory=False, encoding="utf-8", encoding_errors="replace")
    try:
        print(f"[P67] raw: {len(df)} rows, cols={list(df.columns)[:12]}...")
    except UnicodeEncodeError:
        print(f"[P67] raw: {len(df)} rows, {len(df.columns)} cols")

    # DFO columns (typical v0.9.0):
    # ID, Country, MainCause, Began, Ended, Duration, Severity, Dead, Displaced,
    # Damage, MainFloodArea, AffectedSqKm, ...
    # Normalize column names to lowercase with underscores
    df.columns = [c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]

    # Parse dates
    for date_col in ["began", "ended"]:
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    # Parse numeric columns
    numeric_cols = ["dead", "displaced", "damage", "affectedsqkm", "duration",
                     "severity", "severity_class"]
    for nc in numeric_cols:
        for col in df.columns:
            if nc in col.lower():
                df[col] = pd.to_numeric(df[col], errors="coerce")

    # Add year column
    if "began" in df.columns:
        df["year"] = df["began"].dt.year
    elif "year" in df.columns:
        df["year"] = pd.to_numeric(df["year"], errors="coerce")

    df = df.sort_values("began" if "began" in df.columns else df.columns[0]).reset_index(drop=True)

    # Summary stats
    n_countries = df["country"].nunique() if "country" in df.columns else "?"
    n_events = len(df)
    yr_min = int(df["year"].min()) if "year" in df.columns else "?"
    yr_max = int(df["year"].max()) if "year" in df.columns else "?"
    total_deaths = int(df["dead"].sum()) if "dead" in df.columns else "?"

    print(f"[P67] processed: {n_events:,} events, {n_countries} countries, "
          f"{yr_min}-{yr_max}")
    if total_deaths and total_deaths != "?":
        print(f"[P67] total recorded deaths: {total_deaths:,}")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P67] wrote {out_path}  ({len(df):,} rows, {len(df.columns)} columns)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="DFO Flood Observatory global archive v0.9.0. "
              f"5,513 events, 1985-2023. Event-level flood records with "
              "country, cause, dates, severity, and impact estimates.",
    )
    return out_path


if __name__ == "__main__":
    main()