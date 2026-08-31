# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P98 — Process IMBIE ice sheet mass balance Excel into annual time series.

Input:  data/raw/imbie/imbie2018_*.xlsx (or greenland_dynamics_2020_*.xlsx)
Output: data/processed/imbie_mass_balance.parquet

Schema:
    ice_sheet       : str  ("Greenland" | "Antarctica")
    region          : str  (basin/sub-region name, "" for whole-sheet)
    year            : int
    dM_dt_Gt_yr     : float  (rate of mass change, Gt/yr)
    dM_cum_Gt       : float  (cumulative mass change, Gt)
    method          : str  ("altimetry" | "gravimetry" | "input_output" | "combined")
    source_id, extracted_at, processed_at  (provenance stamps)
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed

SOURCE_ID = "IMBIE_ICE_SHEETS"
SERIES_ID = "imbie_mass_balance"


def _find_raw_files(raw_dir: Path) -> list[Path]:
    candidates = sorted(raw_dir.glob("imbie*.xlsx"))
    if not candidates:
        raise FileNotFoundError(f"No IMBIE Excel files in {raw_dir}; run L43 first.")
    return candidates


def _parse_imbie_sheet(df_raw: pd.DataFrame, sheet_name: str, label: str) -> list[dict]:
    """Parse an IMBIE Excel sheet into structured rows.

    IMBIE sheets typically have columns like:
    Year, dM/dt (altimetry), dM/dt (gravimetry), dM/dt (input-output), dM/dt (combined),
    dM (altimetry), dM (gravimetry), ...
    """
    rows = []
    df = df_raw.copy()

    # Clean column names
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]

    # Find year column
    year_col = None
    for c in df.columns:
        if "year" in c or c == "year":
            year_col = c
            break

    if year_col is None:
        # Try first column
        year_col = df.columns[0]

    # Find method columns (rate and cumulative)
    method_cols: dict[str, dict[str, str]] = {}  # method -> {rate_col, cum_col}
    for c in df.columns:
        cl = c.lower()
        if "dM/dt" in cl or "rate" in cl or "dm/dt" in cl:
            # Determine method
            method = "combined"
            for m in ["altimetry", "gravimetry", "input_output", "input-output", "combined"]:
                if m.replace("-", "") in cl.replace("_", ""):
                    method = m
                    break
            if method not in method_cols:
                method_cols[method] = {}
            method_cols[method]["rate_col"] = c
        elif "cumulative" in cl or "dm_cum" in cl or "total" in cl:
            method = "combined"
            for m in ["altimetry", "gravimetry", "input_output", "input-output", "combined"]:
                if m.replace("-", "") in cl.replace("_", ""):
                    method = m
                    break
            if method not in method_cols:
                method_cols[method] = {}
            method_cols[method]["cum_col"] = c

    # If no structured columns found, try all numeric columns as rate estimates
    if not method_cols:
        numeric_cols = [c for c in df.columns
                        if c != year_col and pd.api.types.is_numeric_dtype(df[c])]
        for nc in numeric_cols:
            method = "combined" if "combined" in nc.lower() else nc
            method_cols[method] = {"rate_col": nc}

    # Parse rows
    for _, row in df.iterrows():
        try:
            yr = int(float(row[year_col]))
        except (ValueError, TypeError):
            continue

        if not (1980 < yr < 2030):
            continue

        for method, cols in method_cols.items():
            rate_val = float("nan")
            cum_val = float("nan")

            if "rate_col" in cols:
                try:
                    rate_val = float(row[cols["rate_col"]])
                except (ValueError, TypeError):
                    pass

            if "cum_col" in cols:
                try:
                    cum_val = float(row[cols["cum_col"]])
                except (ValueError, TypeError):
                    pass

            if pd.isna(rate_val) and pd.isna(cum_val):
                continue

            rows.append({
                "ice_sheet": label,
                "region": "",
                "year": yr,
                "dM_dt_Gt_yr": rate_val if not pd.isna(rate_val) else None,
                "dM_cum_Gt": cum_val if not pd.isna(cum_val) else None,
                "method": method,
            })

    return rows


def main() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "imbie"
    files = _find_raw_files(raw_dir)

    all_rows = []
    for fp in files:
        print(f"[P98] reading {fp.name} ...")
        xl = pd.ExcelFile(fp)
        sheet_names = xl.sheet_names
        print(f"[P98] sheets: {sheet_names}")

        for sn in sheet_names:
            # Determine ice sheet from sheet name
            sn_lower = sn.lower()
            if "greenland" in sn_lower or "gris" in sn_lower:
                label = "Greenland"
            elif "antarctica" in sn_lower or "ais" in sn_lower:
                label = "Antarctica"
            elif "dynamics" in sn_lower:
                label = "Greenland"
            else:
                label = sn

            try:
                df_sheet = pd.read_excel(fp, sheet_name=sn)
                rows = _parse_imbie_sheet(df_sheet, sn, label)
                print(f"[P98]   sheet '{sn}' -> {len(rows)} rows (ice_sheet={label})")
                all_rows.extend(rows)
            except Exception as e:
                print(f"[P98]   WARNING: could not parse sheet '{sn}': {e}")

    if not all_rows:
        raise RuntimeError("No IMBIE mass balance records parsed.")

    df = pd.DataFrame(all_rows)
    df = df.drop_duplicates(subset=["ice_sheet", "region", "year", "method"]).reset_index(drop=True)
    df = df.sort_values(["ice_sheet", "year", "method"]).reset_index(drop=True)

    print(f"[P98] parsed {len(df):,} records "
          f"({df['ice_sheet'].unique().tolist()}, {df['year'].min()}-{df['year'].max()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    col_order = ["ice_sheet", "region", "year", "dM_dt_Gt_yr", "dM_cum_Gt", "method"]
    col_order += [c for c in df.columns if c not in col_order]
    df = df[col_order]

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P98] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=files,
        out_path=out_path,
        n_rows=len(df),
        notes="IMBIE ice sheet mass balance (Gt/yr rate + cumulative Gt), by method.",
    )
    return out_path


if __name__ == "__main__":
    main()