# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""Shared NOAA GHG monthly CSV parser. Used by P10-P13.

NOAA GML monthly files (CO2/CH4/N2O) share the format:
  Header comment lines starting with '#'
  Then CSV: year, month, decimal date, average, deseasonalized, ndays, sdev, unc
  Missing sentinels: -9.99, -0.99, -1
Units differ per species (ppm for CO2, ppb for CH4/N2O).
"""

from __future__ import annotations
import sys
from pathlib import Path
from typing import List

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SENTINELS = [-9.99, -0.99, -1, -999.0]


def find_latest_raw(raw_subdir: str, glob: str) -> Path:
    p = Path(__file__).resolve().parent.parent / "data" / "raw" / raw_subdir
    matches = sorted(p.glob(glob))
    if not matches:
        raise FileNotFoundError(f"No raw file in {p} matching {glob}")
    return matches[-1]


def parse_noaa_monthly(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, comment="#")
    # Normalize column names — strip and lowercase
    df.columns = [c.strip().lower() for c in df.columns]
    # Find required columns; NOAA varies slightly (sometimes 'decimal date' vs 'decimal_date')
    if "year" not in df.columns or "month" not in df.columns:
        raise ValueError(f"missing year/month columns in {path}; got {df.columns.tolist()}")
    if "average" not in df.columns:
        raise ValueError(f"missing 'average' column in {path}")
    out = df[["year", "month", "average"]].copy()
    if "deseasonalized" in df.columns:
        out["deseasonalized"] = df["deseasonalized"]
    if "unc" in df.columns:
        out["uncertainty"] = df["unc"]
    out = out.replace(SENTINELS, pd.NA)
    out["date"] = pd.to_datetime(
        out["year"].astype(str) + "-" + out["month"].astype(str).str.zfill(2) + "-01",
        utc=True,
    )
    out = out.dropna(subset=["average"]).sort_values("date").reset_index(drop=True)
    out["year"] = out["year"].astype(int)
    out["month"] = out["month"].astype(int)
    return out


def write_processed(df: pd.DataFrame, source_id: str, series_id: str,
                     in_path: Path, units: str, species: str) -> Path:
    df = attach_provenance_columns(df, source_ids=[source_id])
    df["units"] = units
    df["species"] = species
    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{series_id}.parquet"
    df.to_parquet(out_path, index=False)
    stamp_processed(
        series_id=series_id, source_ids=[source_id], in_paths=[in_path],
        out_path=out_path, n_rows=len(df),
        notes=f"{species} concentration {units}; NOAA GML monthly",
    )
    return out_path
