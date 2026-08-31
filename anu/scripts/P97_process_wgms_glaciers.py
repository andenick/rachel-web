# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P97 — Process WGMS Fluctuations of Glaciers into annual mass balance series.

Input:  data/raw/wgms/wgms_fog_*/ (extracted CSVs)
Output: data/processed/wgms_glacier_mb.parquet

Schema:
    wgms_id            : str  (glacier identifier code)
    glacier_name       : str
    year               : int
    mass_balance_mwe   : float  (annual mass balance, meters water equivalent)
    balance_type       : str  ("annual" | "winter" | "summer")
    latitude           : float
    longitude          : float
    source_id, extracted_at, processed_at  (provenance stamps)

Method:
    - Finds the mass balance CSV in the extracted WGMS archive
    - Parses glacier-level annual balance records
    - WGMS file naming varies by release; look for files matching *mb* / *balance*
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "WGMS_GLACIERS"
SERIES_ID = "wgms_glacier_mb"


def _find_extract_dir(raw_dir: Path) -> Path:
    """Find the most recent extracted WGMS data directory."""
    candidates = sorted(raw_dir.glob("wgms_fog_2*"))
    if not candidates:
        raise FileNotFoundError(f"No WGMS extract dir in {raw_dir}; run L42 first.")
    return candidates[-1]


def _find_mb_csv(extract_dir: Path) -> Path:
    """Locate the mass balance CSV within the WGMS extract tree."""
    # Try common patterns
    patterns = [
        "**/*mb*.csv", "**/*balance*.csv", "**/*mass*.csv",
        "**/*MB*.csv", "**/*BALANCE*.csv", "**/*MASS*.csv",
        "**/*ann*.csv", "**/data/*.csv",
    ]
    for pat in patterns:
        hits = list(extract_dir.glob(pat))
        if hits:
            # Prefer larger files (more likely to be the main data table)
            hits.sort(key=lambda p: p.stat().st_size, reverse=True)
            print(f"[P97] found mass balance CSV: {hits[0].relative_to(extract_dir)}")
            return hits[0]

    # Fallback: list all CSVs and let user pick
    all_csvs = sorted(extract_dir.rglob("*.csv"))
    if all_csvs:
        print(f"[P97] ambiguous — {len(all_csvs)} CSV files found:")
        for c in all_csvs[:20]:
            print(f"  {c.relative_to(extract_dir)} ({c.stat().st_size:,} bytes)")
        raise FileNotFoundError(
            f"Could not identify mass balance CSV among {len(all_csvs)} files. "
            "Update _find_mb_csv() patterns."
        )
    raise FileNotFoundError(f"No CSV files found in {extract_dir}")


def main() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "wgms"
    extract_dir = _find_extract_dir(raw_dir)
    mb_csv = _find_mb_csv(extract_dir)

    print(f"[P97] reading {mb_csv.name}")
    try:
        df = pd.read_csv(mb_csv, low_memory=False)
    except UnicodeDecodeError:
        df = pd.read_csv(mb_csv, encoding="latin-1", low_memory=False)

    print(f"[P97] raw columns: {list(df.columns)}")
    print(f"[P97] raw shape: {df.shape}")

    # WGMS mass balance CSVs typically have columns like:
    # WGMS_ID, GLACIER, YEAR, BALANCE_CODE, ANNUAL_BALANCE, WINTER_BALANCE, SUMMER_BALANCE,
    # LATITUDE, LONGITUDE, ...
    # We do schema inference based on column name heuristics.

    col_map: dict[str, str] = {}

    # Map id column
    for c in df.columns:
        cl = c.strip().lower().replace(" ", "_")
        if cl in ("wgms_id", "glacier_id", "id", "wgmsid"):
            col_map["wgms_id"] = c
            break

    # Map name column
    for c in df.columns:
        cl = c.strip().lower().replace(" ", "_")
        if cl in ("name", "glacier", "glacier_name"):
            col_map["glacier_name"] = c
            break

    # Map year column
    for c in df.columns:
        cl = c.strip().lower().replace(" ", "_")
        if cl in ("year", "ref_year", "survey_year", "date"):
            col_map["year"] = c
            break

    # Map balance columns
    for c in df.columns:
        cl = c.strip().lower().replace(" ", "_")
        if cl in ("annual_balance", "ba", "net_balance", "annual_mass_balance"):
            col_map["annual_balance"] = c
            break

    for c in df.columns:
        cl = c.strip().lower().replace(" ", "_")
        if cl in ("winter_balance", "bw"):
            col_map["winter_balance"] = c
        if cl in ("summer_balance", "bs"):
            col_map["summer_balance"] = c

    for c in df.columns:
        cl = c.strip().lower().replace(" ", "_")
        if cl in ("latitude", "lat"):
            col_map["latitude"] = c
        if cl in ("longitude", "lon", "long", "lng"):
            col_map["longitude"] = c

    # Build output DataFrame
    needed = ["wgms_id", "year", "annual_balance"]
    missing_cols = [k for k in needed if k not in col_map]
    if missing_cols:
        print(f"[P97] WARNING: could not map columns: {missing_cols}")
        print(f"[P97] available columns: {list(df.columns)}")
        # Best-effort: use first 3 numeric columns as id, year, value
        numeric_cols = [c for c in df.columns
                        if pd.api.types.is_numeric_dtype(df[c])]
        if len(numeric_cols) >= 3:
            print(f"[P97] fallback: using first 3 numeric columns")
            col_map["wgms_id"] = df.columns[0]
            col_map["year"] = numeric_cols[0]
            col_map["annual_balance"] = numeric_cols[1]

    rows = []
    for _, row in df.iterrows():
        gid = str(row.get(col_map.get("wgms_id", ""), ""))
        gname = str(row.get(col_map.get("glacier_name", ""), ""))
        year_val = pd.to_numeric(row.get(col_map.get("year", float("nan")), float("nan")), errors="coerce")
        bal_val = pd.to_numeric(row.get(col_map.get("annual_balance", float("nan")), float("nan")), errors="coerce")
        lat_val = pd.to_numeric(row.get(col_map.get("latitude", float("nan")), float("nan")), errors="coerce")
        lon_val = pd.to_numeric(row.get(col_map.get("longitude", float("nan")), float("nan")), errors="coerce")

        if pd.isna(year_val) or pd.isna(bal_val):
            continue

        # Filter balance code: keep only annual-type entries if balance_code exists
        bal_code = ""
        for c in df.columns:
            cl = c.strip().lower().replace(" ", "_")
            if cl in ("balance_code", "code", "ba_code"):
                bal_code = str(row.get(c, "")).strip().upper()
                break
        if bal_code and "ANNUAL" not in bal_code and bal_code not in ("BA", "B"):
            continue

        # Year sanity: 1900 < year < 2030
        if not (1900 < year_val < 2030):
            continue

        rows.append({
            "wgms_id": gid,
            "glacier_name": gname if gname and gname != "nan" else gid,
            "year": int(year_val),
            "mass_balance_mwe": float(bal_val),
            "latitude": float(lat_val) if not pd.isna(lat_val) else None,
            "longitude": float(lon_val) if not pd.isna(lon_val) else None,
        })

    if not rows:
        raise RuntimeError("No valid glacier mass balance records found.")

    df_out = pd.DataFrame(rows)
    df_out = df_out.drop_duplicates(subset=["wgms_id", "year"]).reset_index(drop=True)
    print(f"[P97] parsed {len(df_out):,} glacier-year records "
          f"({df_out['year'].min()}-{df_out['year'].max()})")

    df_out = attach_provenance_columns(df_out, source_ids=[SOURCE_ID])

    # Organize columns
    col_order = ["wgms_id", "glacier_name", "year", "mass_balance_mwe",
                 "latitude", "longitude"]
    col_order += [c for c in df_out.columns if c not in col_order]
    df_out = df_out[col_order]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df_out.to_parquet(out_path, index=False)
    print(f"[P97] wrote {out_path}  ({len(df_out):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[mb_csv],
        out_path=out_path,
        n_rows=len(df_out),
        notes="WGMS FoG annual glacier mass balance (m w.e.); multi-glacier panel.",
    )
    return out_path


if __name__ == "__main__":
    main()