# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M15 — Merge paleoclimate reconstructions into unified STUDY_15 panel.

Takes processed parquets from multiple paleoclimate sources, standardizes
to age_ka_BP (thousands of years before 1950 CE), and concatenates into
one long-form panel.

Output: data/merged/STUDY_15_paleo_panel.parquet

Schema:
    age_ka_BP       float64   age in thousands of years before 1950 CE
    value           float64   measurement value
    variable        str       variable name (co2_ppm, temp_anomaly_c, etc.)
    source          str       source identifier
    units           str       measurement units

Age convention:
    0 ka BP = 1950 CE
    negative ages = modern (after 1950 CE, e.g., year 2024 ≈ -0.074 ka BP)
    Positive ages = before 1950 CE

Sources:
    EPICA_CO2 (Luthi/Monnin): 800kyr ice core CO2
    EPICA_TEMP (Jouzel 2007): 800kyr deuterium + temperature
    Bereiter CO2 (2015): Antarctic composite 800kyr CO2
    Vostok CO2 (Petit 1999): 420kyr ice core CO2
    Law Dome (MacFarling Meure 2006): 2000yr CO2/CH4/N2O
    LR04 Benthic (Lisiecki & Raymo 2005): 5.3Myr benthic d18O
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_15_paleo_panel.parquet"


# Map each processed parquet to its metadata
# Format: (parquet_filename, variable_name, source_label, units, age_column_name)
SOURCE_SPECS = [
    # Ice core CO2
    ("epica_co2.parquet",      "co2_ppm",         "EPICA_CO2",    "ppmv",      "age_bp"),
    ("bereiter_co2.parquet",   "co2_ppm",         "Bereiter_CO2", "ppmv",      "age_bp"),
    ("vostok_co2.parquet",     "co2_ppm",         "Vostok_CO2",   "ppmv",      "age_yr_bp"),
    ("law_dome_co2.parquet",   "co2_ppm",         "Law_Dome",     "ppm",       "age_yr_bp"),

    # Ice core temperature
    ("epica_temp.parquet",     "temp_anomaly_c",  "EPICA_TEMP",   "deg_C",     "age_bp"),

    # Holocene temperature
    ("temp12k_stack.parquet",    "temp_anomaly_c",  "Temp12k",      "deg_C",     "age_yr_bp"),

    # Marine sediment d18O
    ("lr04_benthic.parquet",   "d18o_per_mil",    "LR04_Benthic", "per_mil",   "age_ka"),

    # Additional Law Dome gases
    ("law_dome_ch4.parquet",   "ch4_ppb",         "Law_Dome",     "ppb",       "age_yr_bp"),
    ("law_dome_n2o.parquet",   "n2o_ppb",         "Law_Dome",     "ppb",       "age_yr_bp"),
]


def _yr_bp_to_ka(age_bp: pd.Series) -> pd.Series:
    """Convert years BP to ka BP (thousands of years before present)."""
    return age_bp / 1000.0


def _load_and_standardize(parquet_name: str, variable: str, source: str,
                          units: str, age_col: str) -> pd.DataFrame | None:
    """Load a processed parquet, standardize to age_ka_BP + value, return DataFrame."""
    path = PROCESSED / parquet_name
    if not path.exists():
        print(f"  [SKIP] {parquet_name} — not found")
        return None

    df = pd.read_parquet(path)
    print(f"  {parquet_name:<30} {len(df):>6,} rows loaded")

    if age_col not in df.columns:
        print(f"  [SKIP] {parquet_name} — age column '{age_col}' not found; columns: {list(df.columns)[:8]}")
        return None

    # Find the value column
    # For epica_temp, there are multiple columns — pick temp_c
    # For temp12k, the column is directly named temp_anomaly_c
    val_col = None
    if variable == "temp_anomaly_c":
        for candidate in ["temp_anomaly_c", "temp_c", "temperature_c"]:
            if candidate in df.columns:
                val_col = candidate
                break
    else:
        # Try: co2_ppmv, co2_ppm, ch4_ppb, n2o_ppb, d18o_per_mil
        val_col = None
        for candidate in [f"{variable.split('_')[0]}_ppmv", f"{variable.split('_')[0]}_ppm",
                          variable, "ch4_ppb", "n2o_ppb", "d18o_per_mil", "co2_ppmv"]:
            if candidate in df.columns:
                val_col = candidate
                break

    if val_col is None:
        # Fallback: use second or third column
        numeric_cols = [c for c in df.columns if c not in (age_col, "source_id", "extracted_at",
                          "processed_at", "std_error", "deuterium_per_mil")]
        val_col = numeric_cols[0] if numeric_cols else None

    if val_col is None:
        print(f"  [SKIP] {parquet_name} — no value column found")
        return None

    # Build output
    out = pd.DataFrame()
    # LR04 uses age_ka (already in kiloyears) — others use years BP
    if age_col == "age_ka":
        out["age_ka_BP"] = pd.to_numeric(df[age_col], errors="coerce")
    else:
        out["age_ka_BP"] = _yr_bp_to_ka(pd.to_numeric(df[age_col], errors="coerce"))
    out["value"] = pd.to_numeric(df[val_col], errors="coerce")
    out["variable"] = variable
    out["source"] = source
    out["units"] = units

    out = out.dropna(subset=["age_ka_BP", "value"])
    out = out.sort_values("age_ka_BP").reset_index(drop=True)

    print(f"    -- {len(out):>6,} valid rows  "
          f"(age: {out['age_ka_BP'].min():.2f} - {out['age_ka_BP'].max():.2f} ka BP, "
          f"value: {out['value'].min():.3f} - {out['value'].max():.3f} {units})")
    return out


def main() -> Path:
    print("[M15] Building paleoclimate panel...\n")

    frames = []
    source_ids_used = []

    for parquet_name, variable, source, units, age_col in SOURCE_SPECS:
        df = _load_and_standardize(parquet_name, variable, source, units, age_col)
        if df is not None:
            frames.append(df)
            if source not in source_ids_used:
                source_ids_used.append(source)

    if not frames:
        raise RuntimeError("No paleoclimate data loaded — run processors first")

    panel = pd.concat(frames, ignore_index=True)
    panel = panel.sort_values(["source", "age_ka_BP"]).reset_index(drop=True)

    print(f"\n[M15] Concatenated panel: {len(panel):,} rows")
    print(f"      Sources: {len(source_ids_used)} — {source_ids_used}")
    print(f"      Variables: {sorted(panel['variable'].unique())}")
    print(f"      Age range: {panel['age_ka_BP'].min():.2f} to {panel['age_ka_BP'].max():.2f} ka BP")

    # Provenance
    panel = attach_provenance_columns(panel, source_ids=source_ids_used)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"\n[M15] wrote {OUT}  ({len(panel):,} rows)")

    # Key stats
    co2_modern = panel[(panel["variable"] == "co2_ppm") & (panel["age_ka_BP"] < 0.15)]
    co2_peak = panel[(panel["variable"] == "co2_ppm")]
    temp_holocene = panel[(panel["variable"] == "temp_anomaly_c") & (panel["age_ka_BP"] < 12)]

    if not co2_modern.empty:
        print(f"\n[M15] Modern CO2 (last 150 yr): {co2_modern['value'].max():.1f} ppmv (max)")
    if not co2_peak.empty:
        print(f"      Paleo CO2 max: {co2_peak['value'].max():.1f} ppmv")
    if not temp_holocene.empty:
        print(f"      EPICA temp range: {temp_holocene['value'].min():.1f} to {temp_holocene['value'].max():.1f} °C")

    stamp_processed(
        series_id="STUDY_15_paleo_panel",
        source_ids=source_ids_used,
        in_paths=[PROCESSED / s[0] for s in SOURCE_SPECS],
        out_path=OUT,
        n_rows=len(panel),
        notes="Paleoclimate panel: ice cores (CO2, temp, CH4, N2O) + marine d18O; 0 to 5.3 Myr BP",
    )

    return OUT


if __name__ == "__main__":
    main()