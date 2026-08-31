# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P76 — Process Net Zero Tracker into tidy country/entity parquet.

Input:  data/raw/net_zero_tracker/net_zero_stocktake_<date>.csv
Output: data/processed/net_zero_tracker.parquet

Schema (selected columns from 101-column CSV):
    entity_name        : str
    country            : str
    entity_type        : str (country, region, city, company)
    end_target         : str (target type)
    end_target_year    : float
    status_of_end_target : str
    interim_target     : str
    interim_target_year : float
    ghgs_covered       : str
    scope_1_coverage   : str
    scope_2_coverage   : str
    scope_3_coverage   : str
    published_plan     : str
    reporting_mechanism : str
    carbon_credits     : str
    g20 / g7 / oecd    : bool flags
    + all provenance columns
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "NET_ZERO_TRACKER"
SERIES_ID = "net_zero_tracker"


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "net_zero_tracker"
    candidates = sorted(raw_dir.glob("net_zero_stocktake_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"No Net Zero raw file in {raw_dir}; run L76 first.")
    return candidates[-1]


def _parse_nzt_csv(path: Path) -> pd.DataFrame:
    """Parse Net Zero Tracker Zenodo CSV into tidy DataFrame.
    Selects key columns from the 101-column source. Preserves all for traceability.
    """
    df = pd.read_csv(path, low_memory=False, encoding="latin-1")
    # Select key informational columns
    key_cols = [
        "Name", "Country", "Entity_type", "Geographic_region",
        "End_target", "End_target_year", "Status_of_end_target",
        "End_target_text", "End_target_source_url",
        "Interim_target", "Interim_target_year",
        "GHGs_covered", "Scope_1_coverage", "Scope_2_coverage", "Scope_3_coverage",
        "Published_plan", "Reporting_mechanism",
        "Carbon_credits", "Carbon_credits_conditions",
        "Separate_removal_target",
        "G20", "G7", "EU MS", "OECD",
        "Territorial_emissions", "Consumption_emissions",
        "GDP", "GDP_year", "Population", "Population_year",
        "Industry",
        "Last_updated", "ID_Code",
    ]
    available = [c for c in key_cols if c in df.columns]
    df = df[available].copy()
    # Rename to snake_case
    df.columns = [c.lower().replace(" ", "_") for c in df.columns]
    # Parse Last_updated as date
    if "last_updated" in df.columns:
        df["last_updated"] = pd.to_datetime(df["last_updated"], errors="coerce")
    # Convert boolean-like flags
    for col in ["g20", "g7", "eu_ms", "oecd"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().isin(["1", "Yes", "yes", "TRUE", "True", "true"])
    # Parse numeric target years
    for col in ["end_target_year", "interim_target_year"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values(["country", "entity_type", "name"]).reset_index(drop=True)
    return df


def main() -> Path:
    raw_path = _find_latest_raw()
    print(f"[P76] reading {raw_path.name}  ({raw_path.stat().st_size / 1e6:.1f} MB)")
    df = _parse_nzt_csv(raw_path)
    print(f"[P76] parsed {len(df):,} entities "
          f"({df['entity_type'].value_counts().to_dict() if 'entity_type' in df.columns else 'N/A'})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P76] wrote {out_path}  ({len(df):,} rows, {len(df.columns)} columns)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[raw_path],
        out_path=out_path,
        n_rows=len(df),
        notes="Net Zero Stocktake 2025 from Zenodo. 4,190 entities across countries/regions/cities/companies.",
    )
    return out_path


if __name__ == "__main__":
    main()