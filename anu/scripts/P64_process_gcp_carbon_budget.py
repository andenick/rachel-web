# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P64 -- Process GCP Carbon Budget 2024 CSVs into tidy parquet.

Input:  data/raw/gcp_carbon_budget/ (CSV files from L64)
Output: data/processed/gcp_carbon_budget_2024.parquet

Two CSVs from GCB 2024:
  1. Global_Carbon_Budget_2024_v1.0.csv  (global budget overview)
  2. GCB2024v18_MtCO2_flat.csv  (national fossil CO2, country-level)

2026-07-04: format changed from ZIP-of-XLSX to direct CSVs. ICOS XLSX workbook
requires browser-based license acceptance and is not auto-downloadable.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "GCP_CARBON_BUDGET"
HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"


def _find_raw_dir() -> Path:
    raw_dir = HERE / "data" / "raw" / "gcp_carbon_budget"
    if not raw_dir.exists():
        raise FileNotFoundError(f"No GCP raw data at {raw_dir}; run L64 first.")
    return raw_dir


def _parse_global_budget_csv(csv_path: Path) -> pd.DataFrame:
    """Parse GCP global budget CSV. Returns long-format dataframe."""
    print(f"[P64] reading global budget from {csv_path.name}")
    df = pd.read_csv(csv_path)
    print(f"[P64]   columns: {list(df.columns)[:15]}")

    # GCP budget CSV: Year, then budget components
    year_col = next((c for c in df.columns if c.lower() == "year"), df.columns[0])
    df = df.rename(columns={year_col: "year"})

    # Auto-detect component columns (non-year)
    component_cols = [c for c in df.columns if c != "year"]
    if not component_cols:
        raise RuntimeError(
            f"No component columns found in {csv_path.name}: {list(df.columns)}"
        )

    long = df.melt(id_vars=["year"], value_vars=component_cols,
                    var_name="component", value_name="value")
    long["year"] = pd.to_numeric(long["year"], errors="coerce")
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    long = long.dropna(subset=["year", "value"])
    long = long.sort_values(["component", "year"]).reset_index(drop=True)
    long["units"] = "GtC"  # Global Carbon Budget uses GtC
    long["sheet"] = "global_budget"
    return long


def _parse_national_csv(csv_path: Path) -> pd.DataFrame:
    """Parse GCP national fossil CO2 flat CSV."""
    print(f"[P64] reading national emissions from {csv_path.name}")
    df = pd.read_csv(csv_path, low_memory=False)
    print(f"[P64]   columns: {list(df.columns)[:15]}")

    # GCB2024v18_MtCO2_flat.csv: Country, ISO 3166-1 alpha-3, UN M49, Year,
    #   Total, Coal, Oil, Gas, Cement, Flaring, Other, Per Capita
    year_col = next((c for c in df.columns if c.lower() == "year"), None)

    if year_col:
        df = df.rename(columns={year_col: "year"})
        iso_col = next(
            (c for c in df.columns
             if any(k in c for k in ("ISO", "iso")) and "3" in c),
            next((c for c in df.columns if "ISO" in c), None)
        )
        if iso_col:
            df = df.rename(columns={iso_col: "iso3"})
        country_col = next((c for c in df.columns if "ountry" in c), None)
        if country_col:
            df = df.rename(columns={country_col: "country"})
        df["sheet"] = "national_fossil"
        df["units"] = "MtCO2"
        if "Total" in df.columns:
            df = df.rename(columns={"Total": "value"})
        return df

    # Fallback: try melt approach
    year_cols = [c for c in df.columns
                 if str(c).isdigit() and 1750 <= int(c) <= 2030]
    id_cols = [c for c in df.columns if c not in year_cols]

    if year_cols:
        long = df.melt(id_vars=id_cols, value_vars=year_cols,
                        var_name="year", value_name="value")
        long["year"] = pd.to_numeric(long["year"], errors="coerce")
        long["value"] = pd.to_numeric(long["value"], errors="coerce")
        long = long.dropna(subset=["year", "value"])
        iso_col = next((c for c in id_cols if "ISO" in c), None)
        if iso_col:
            long = long.rename(columns={iso_col: "iso3"})
        long["sheet"] = "national_fossil"
        long["units"] = "MtCO2"
        return long

    return df


def main() -> Path:
    raw_dir = _find_raw_dir()
    csv_files = sorted(raw_dir.glob("*.csv"))
    xlsx_files = sorted(raw_dir.glob("*.xlsx"))

    if not csv_files and not xlsx_files:
        raise FileNotFoundError(
            f"No CSV or XLSX files in {raw_dir}; run L64 first. "
            f"Files found: {list(raw_dir.iterdir())}"
        )

    all_frames = []

    # Process CSV files (2026-07-04 format)
    for cf in csv_files:
        fname = cf.name.lower()
        try:
            if "global" in fname or "budget" in fname:
                parsed = _parse_global_budget_csv(cf)
            elif "fossil" in fname or "mtco2" in fname:
                parsed = _parse_national_csv(cf)
            else:
                print(f"[P64] unknown CSV type for {cf.name}; trying as global budget")
                parsed = _parse_global_budget_csv(cf)
            all_frames.append(parsed)
            print(f"[P64]   {cf.name}: {len(parsed):,} rows")
        except Exception as e:
            print(f"[P64] WARNING: CSV parse failed for {cf.name}: {e}")

    # Process XLSX files (legacy format)
    for xf in xlsx_files:
        fname = xf.name.lower()
        try:
            if "global" in fname or "budget" in fname:
                parsed = _parse_global_budget_csv(xf)
            elif "fossil" in fname:
                parsed = _parse_national_csv(xf)
            else:
                parsed = _parse_global_budget_csv(xf)
            all_frames.append(parsed)
            print(f"[P64]   {xf.name}: {len(parsed):,} rows")
        except Exception as e:
            print(f"[P64] WARNING: XLSX parse failed for {xf.name}: {e}")

    if not all_frames:
        raise RuntimeError("No sheets parsed. Check L64 output.")

    combined = pd.concat(all_frames, ignore_index=True)
    combined = attach_provenance_columns(combined, source_ids=[SOURCE_ID])

    out_path = PROC / "gcp_carbon_budget_2024.parquet"
    PROC.mkdir(parents=True, exist_ok=True)
    combined.to_parquet(out_path, index=False)

    n_sheets = combined["sheet"].nunique() if "sheet" in combined.columns else 1
    print(f"[P64] wrote {out_path} ({len(combined):,} rows, {n_sheets} sheets)")

    stamp_processed(
        series_id="gcp_carbon_budget_2024",
        source_ids=[SOURCE_ID],
        in_paths=csv_files + xlsx_files,
        out_path=out_path,
        n_rows=len(combined),
        notes="GCP Carbon Budget 2024 v1.0 (CSV). Global budget + national fossil CO2. "
              "Units: GtC (global budget), MtCO2 (national). "
              "Full Excel workbook on ICOS portal (license gated).",
    )
    return out_path


if __name__ == "__main__":
    main()