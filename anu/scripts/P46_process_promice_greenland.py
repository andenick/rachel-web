# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P46 — Process PROMICE Greenland ice sheet mass balance CSV into annual series.

Input:  data/raw/promice/MB_SMB_D_BMB_ann_*.csv
        data/raw/promice/MB_SMB_D_BMB_*.csv
Output: data/processed/promice_mass_balance.parquet

Schema:
    date                : datetime64[ns, UTC]  (year start or month start)
    year                : int
    month               : int | None  (None for annual records)
    mass_balance_Gt     : float  (total mass balance, Gt)
    smb_Gt              : float  (surface mass balance, Gt)
    discharge_Gt        : float  (ice discharge, Gt)
    basal_mb_Gt         : float  (basal mass balance, Gt)
    record_type         : str  ("annual" | "monthly")
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "PROMICE_GREENLAND"
SERIES_ID = "promice_mass_balance"


def _find_raw_files(raw_dir: Path) -> list[Path]:
    candidates = sorted(raw_dir.glob("MB_SMB_D_BMB*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No PROMICE CSV files in {raw_dir}; run L46 first.")
    return candidates


def _parse_promice_csv(path: Path) -> pd.DataFrame:
    """Parse PROMICE mass balance CSV with column-name heuristics.

    Expected columns (vary per file):
    - Annual (MB_SMB_D_BMB_ann.csv): Year, SMB (Gt), D (Gt), BMB (Gt), MB (Gt)
    - Full (MB_SMB_D_BMB.csv): Time, SMB, D, BMB, MB
    """
    df = pd.read_csv(path)
    print(f"[P46] columns: {list(df.columns)}")
    print(f"[P46] first rows:\n{df.head(2)}")

    # Normalize column names
    df.columns = [str(c).strip() for c in df.columns]

    # Map columns
    col_map: dict[str, str] = {}
    for c in df.columns:
        cl = c.lower()
        if cl in ("year", "time", "date"):
            col_map["year"] = c
        elif cl in ("mb", "mass_balance", "total_mb", "total_mass_balance"):
            col_map["mb"] = c
        elif cl in ("smb", "surface_mass_balance"):
            col_map["smb"] = c
        elif cl in ("d", "discharge", "ice_discharge", "solid_ice_discharge"):
            col_map["discharge"] = c
        elif cl in ("bmb", "basal_mb", "basal_mass_balance"):
            col_map["basal_mb"] = c

    # Fallback: try position-based mapping
    numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if "mb" not in col_map and len(numeric_cols) >= 4:
        # Typical order: SMB, D, BMB, MB (or variations)
        col_map["smb"] = numeric_cols[0]
        col_map["discharge"] = numeric_cols[1]
        col_map["basal_mb"] = numeric_cols[2]
        col_map["mb"] = numeric_cols[3]
    elif "mb" not in col_map and len(numeric_cols) >= 1:
        col_map["mb"] = numeric_cols[-1]

    if "year" not in col_map:
        col_map["year"] = df.columns[0]

    rows = []
    for _, row in df.iterrows():
        yr = pd.to_numeric(row.get(col_map.get("year", float("nan")), float("nan")), errors="coerce")
        if pd.isna(yr) or yr < 1840 or yr > 2030:
            continue

        mb = pd.to_numeric(row.get(col_map.get("mb", float("nan")), float("nan")), errors="coerce")
        smb = pd.to_numeric(row.get(col_map.get("smb", float("nan")), float("nan")), errors="coerce")
        discharge = pd.to_numeric(row.get(col_map.get("discharge", float("nan")), float("nan")), errors="coerce")
        basal = pd.to_numeric(row.get(col_map.get("basal_mb", float("nan")), float("nan")), errors="coerce")

        rows.append({
            "date": pd.Timestamp(year=int(yr), month=1, day=1, tz="UTC"),
            "year": int(yr),
            "month": None,
            "mass_balance_Gt": float(mb) if not pd.isna(mb) else None,
            "smb_Gt": float(smb) if not pd.isna(smb) else None,
            "discharge_Gt": float(discharge) if not pd.isna(discharge) else None,
            "basal_mb_Gt": float(basal) if not pd.isna(basal) else None,
            "record_type": "annual",
        })

    return pd.DataFrame(rows)


def main() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "promice"
    files = _find_raw_files(raw_dir)

    all_frames = []
    for fp in files:
        print(f"[P46] processing {fp.name} ...")
        try:
            df_part = _parse_promice_csv(fp)
            all_frames.append(df_part)
            print(f"[P46]   parsed {len(df_part)} records")
        except Exception as e:
            print(f"[P46]   WARNING: {e}")

    if not all_frames:
        raise RuntimeError("No PROMICE records parsed.")

    df = pd.concat(all_frames, ignore_index=True)
    df = df.drop_duplicates(subset=["year", "record_type"]).reset_index(drop=True)
    df = df.sort_values("date").reset_index(drop=True)

    print(f"[P46] total {len(df):,} records ({df['year'].min()}-{df['year'].max()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    col_order = ["date", "year", "month", "mass_balance_Gt", "smb_Gt",
                 "discharge_Gt", "basal_mb_Gt", "record_type"]
    col_order += [c for c in df.columns if c not in col_order]
    df = df[col_order]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P46] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=files,
        out_path=out_path,
        n_rows=len(df),
        notes="PROMICE Greenland ice sheet mass balance (Gt): SMB, D, BMB, total MB. "
              "CC0 public domain. Updated through present.",
    )
    return out_path


if __name__ == "__main__":
    main()