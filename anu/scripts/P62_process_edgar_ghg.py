# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P62 -- Process EDGAR 2025 GHG country totals into tidy parquet.

Input:  data/raw/edgar/ (CSV files from L62)
Output: data/processed/edgar_ghg_country_totals.parquet

Schema:
    iso3, year, gas, sector, emissions_kt, units, source_id, extracted_at, processed_at

Reads EDGAR country-total CSVs (extracted from ZIPs by L62).
EDGAR uses ISO3 country codes and IPCC sector codes.
2026-07-04: updated for EDGAR_2025_GHG (supersedes v8.0).
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "EDGAR_GHG"
SERIES_ID = "edgar_ghg_country_totals"


def _find_raw_dir() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "edgar"
    if not raw_dir.exists():
        raise FileNotFoundError(f"No edgar raw data at {raw_dir}; run L62 first.")
    return raw_dir


def _parse_edgar_csv(path: Path, gas_label: str) -> pd.DataFrame:
    """Parse a single EDGAR country-total CSV.

    EDGAR CSVs typically have: Country, ISO3, Sector, <year columns>...
    Header rows vary by version; this function auto-detects.
    """
    # Read raw lines to find the data start
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    # Find the header line (contains ISO or Country)
    header_idx = None
    for i, line in enumerate(lines[:20]):
        if "ISO" in line or "Country" in line or "country" in line:
            header_idx = i
            break
    if header_idx is None:
        header_idx = 0

    df = pd.read_csv(path, skiprows=header_idx, encoding="utf-8", encoding_errors="replace")
    # Standardize columns
    df.columns = [c.strip() for c in df.columns]
    print(f"[P62]   {path.name}: {len(df)} rows, cols={list(df.columns)[:8]}")

    # Identify year columns (numeric)
    year_cols = []
    for c in df.columns:
        try:
            int(c)
            year_cols.append(c)
        except (ValueError, TypeError):
            pass

    id_cols = [c for c in df.columns
               if c.lower() in ("country", "iso3", "iso", "sector", "name", "code")]
    if not year_cols:
        print(f"[P62] WARNING: no year columns found in {path.name}; skipping")
        return pd.DataFrame()

    # Melt years to rows
    long = df.melt(id_vars=id_cols, value_vars=year_cols,
                    var_name="year", value_name="emissions")
    long["year"] = pd.to_numeric(long["year"], errors="coerce")
    long["emissions"] = pd.to_numeric(long["emissions"], errors="coerce")
    long = long.dropna(subset=["year", "emissions"])

    # Normalize columns
    iso_col = next((c for c in id_cols if c.lower() in ("iso3", "iso")), None)
    if iso_col:
        long = long.rename(columns={iso_col: "iso3"})
    sector_col = next((c for c in id_cols if "sector" in c.lower()), None)

    long["gas"] = gas_label
    long["units"] = "kt"  # EDGAR reports in kilotonnes
    long["sector"] = long[sector_col] if sector_col else "total"

    cols = ["iso3", "year", "gas", "sector", "emissions", "units"]
    available = [c for c in cols if c in long.columns]
    return long[available].copy()


def main() -> Path:
    raw_dir = _find_raw_dir()
    csv_files = sorted(raw_dir.glob("*.csv"))

    # Also check for extracted CSVs inside subdirectories
    all_csvs = list(csv_files)
    for sub in raw_dir.glob("*/"):
        all_csvs.extend(sorted(sub.glob("*.csv")))

    if not all_csvs:
        raise FileNotFoundError(f"No CSVs found in {raw_dir}; L62 may not have completed downloads.")

    # Gas labels inferred from filenames
    gas_map = {"co2": "CO2", "ch4": "CH4", "n2o": "N2O"}

    frames = []
    for cf in all_csvs:
        fname = cf.name.lower()
        gas_label = "GHG"
        for key, label in gas_map.items():
            if key in fname:
                gas_label = label
                break
        try:
            parsed = _parse_edgar_csv(cf, gas_label)
            if not parsed.empty:
                frames.append(parsed)
        except Exception as e:
            print(f"[P62] WARNING: could not parse {cf.name}: {e}")

    if not frames:
        # Fallback: if CSVs aren't parseable, check for XLSX from Zenodo fallback
        xlsx_files = list(raw_dir.glob("*.xlsx"))
        for xf in xlsx_files:
            try:
                df = pd.read_excel(xf)
                print(f"[P62] read Excel: {xf.name}, {len(df)} rows, cols={list(df.columns)[:8]}")
                # Attempt to parse as long-format emissions
                year_cols = [c for c in df.columns if isinstance(c, int) or str(c).isdigit()]
                if year_cols:
                    id_cols = [c for c in df.columns if c not in year_cols]
                    long = df.melt(id_vars=id_cols, value_vars=year_cols,
                                    var_name="year", value_name="emissions")
                    long["year"] = pd.to_numeric(long["year"], errors="coerce")
                    long["emissions"] = pd.to_numeric(long["emissions"], errors="coerce")
                    long = long.dropna(subset=["year", "emissions"])
                    long["gas"] = "CO2"
                    long["iso3"] = long.get("iso3", long.get("ISO3", long.get("iso", "XXX")))
                    long["units"] = "kt"
                    frames.append(long[["iso3", "year", "gas", "emissions", "units"]])
            except Exception as e:
                print(f"[P62] WARNING: Excel parse failed for {xf.name}: {e}")

    if not frames:
        raise RuntimeError(f"No parseable data in {raw_dir}. Check L62 output.")

    df = pd.concat(frames, ignore_index=True)
    df["year"] = df["year"].astype(int)
    df = df.sort_values(["iso3", "gas", "year"]).reset_index(drop=True)

    print(f"[P62] combined: {len(df):,} rows, {df['iso3'].nunique()} countries, "
          f"{df['gas'].nunique()} gases, {df['year'].min()}-{df['year'].max()}")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P62] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_dir],
        out_path=out_path,
        n_rows=len(df),
        notes="EDGAR 2025 GHG country-level emissions (CO2, CH4, N2O). "
              "Units: kt (kilotonnes). IPCC sector codes. 1970-2024.",
    )
    return out_path


if __name__ == "__main__":
    main()