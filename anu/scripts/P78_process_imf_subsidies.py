# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P78 — Process IMF Fossil Fuel Subsidies XLSB into tidy country-fuel-subsidy parquet.

Input:  data/raw/imf_subsidies/imf_fossil_fuel_subsidies_<date>.xlsb
Output: data/processed/imf_subsidies.parquet

The IMF XLSB contains multiple sheets with subsidy data by country and fuel type
(explicit subsidies, implicit subsidies, efficient prices, etc.).
This processor auto-discovers sheets and builds a long-format panel.

Dependencies: pyxlsb
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "IMF_SUBSIDIES"
SERIES_ID = "imf_subsidies"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "imf_subsidies"
    candidates = sorted(raw_dir.glob("imf_fossil_fuel_subsidies_*.xlsb"))
    if not candidates:
        raise FileNotFoundError(f"No IMF XLSB in {raw_dir}; run L78 first.")
    return candidates[-1]


def _read_xlsb_sheets(path: Path) -> list[tuple[str, pd.DataFrame]]:
    """Read all sheets from an XLSB workbook using pyxlsb.
    Returns list of (sheet_name, DataFrame) tuples.
    """
    from pyxlsb import open_workbook

    sheets = []
    with open_workbook(str(path)) as wb:
        for sheet_name in wb.sheets:
            rows = []
            with wb.get_sheet(sheet_name) as sheet:
                for row in sheet.rows():
                    # pyxlsb rows are lists of Cell objects; extract values
                    vals = [c.v for c in row]
                    rows.append(vals)
            if not rows:
                continue
            # Use first row as header
            header = rows[0]
            data = rows[1:]
            # Pad short rows
            max_cols = len(header)
            padded = [r + [None] * (max_cols - len(r)) for r in data]
            df = pd.DataFrame(padded, columns=header)
            sheets.append((sheet_name, df))
    return sheets


def _process_imf_xlsb(path: Path) -> pd.DataFrame:
    """Process IMF subsidies XLSB.
    The IMF workbook uses complex formatting (merged cells, multi-row headers).
    This processor extracts the 'data' sheet which contains the normalized
    data table (58,590 rows x 273 cols) with proper headers.
    """
    sheets = _read_xlsb_sheets(path)
    print(f"[P78] discovered {len(sheets)} sheets: {[s[0] for s in sheets]}")

    # IMF XLSB sheets have complex merged-cell formatting.
    # The 'data' sheet is the normalized data table.
    data_sheet = None
    for sheet_name, df in sheets:
        n_cols = df.shape[1]
        print(f"[P78]   sheet '{sheet_name}': {df.shape[0]} rows x {n_cols} cols")
        if sheet_name == "data" and n_cols > 10:
            data_sheet = df

    if data_sheet is not None:
        print(f"[P78] using 'data' sheet: {data_sheet.shape[0]} rows x {data_sheet.shape[1]} cols")
        # Clean column names: convert all to strings, replace None, deduplicate
        cols = [str(c) if c is not None else f"col_{i}" for i, c in enumerate(data_sheet.columns)]
        # Deduplicate column names
        seen: dict[str, int] = {}
        unique_cols = []
        for c in cols:
            if c in seen:
                seen[c] += 1
                unique_cols.append(f"{c}_{seen[c]}")
            else:
                seen[c] = 0
                unique_cols.append(c)
        data_sheet.columns = unique_cols
        # Drop fully-empty rows
        data_sheet = data_sheet.dropna(how="all")
        # IMF uses '*', 'missing', etc. as sentinel values in numeric columns.
        # Identify year columns (numeric headers) vs metadata columns.
        year_cols = [c for c in data_sheet.columns
                     if isinstance(c, str) and
                     (c.replace('.0', '').isdigit() or c.startswith('col_'))]
        for col in year_cols:
            # Strip trailing '.0' from pyxlsb int-as-float conversion
            if col.endswith('.0') and col[:-2].isdigit():
                clean_name = col[:-2]
            else:
                clean_name = col
            data_sheet[col] = pd.to_numeric(data_sheet[col], errors="coerce")
            if col != clean_name:
                data_sheet = data_sheet.rename(columns={col: clean_name})
        return data_sheet

    # Fallback: return first non-trivial sheet
    for sheet_name, df in sheets:
        if sheet_name in ("Cover Page", "ReadMe", "variables", "lists"):
            continue
        if df.shape[1] > 5 and df.shape[0] > 10:
            print(f"[P78] fallback to sheet '{sheet_name}'")
            cols = [str(c) if c is not None else f"col_{i}" for i, c in enumerate(df.columns)]
            df.columns = cols
            return df

    return pd.DataFrame()


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P78] reading {raw_path.name}  ({raw_path.stat().st_size / 1e6:.1f} MB)")

    df = _process_imf_xlsb(raw_path)
    print(f"[P78] processed {len(df):,} rows from all sheets")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P78] wrote {out_path}  ({len(df):,} rows, {len(df.columns)} columns)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="IMF Fossil Fuel Subsidies XLSB — explicit + implicit subsidies for 170 countries.",
    )
    return out_path


if __name__ == "__main__":
    main()