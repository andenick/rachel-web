# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""M09 — Build wide-format country-year energy panel from OWID Energy."""
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed

HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_09_energy_panel.parquet"


def main() -> Path:
    long = pd.read_parquet(PROC / "owid_energy_panel.parquet")
    pivot = long.pivot_table(index=["iso3", "country", "year"],
                              columns="indicator", values="value", aggfunc="first").reset_index()
    pivot.columns.name = None
    pivot = pivot.sort_values(["iso3", "year"]).reset_index(drop=True)
    pivot = attach_provenance_columns(pivot, source_ids=["OWID_ENERGY"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pivot.to_parquet(OUT, index=False)
    print(f"[M09] wrote {OUT}  ({len(pivot):,} rows, {pivot['iso3'].nunique()} entities, {pivot['year'].min()}-{pivot['year'].max()})")
    stamp_processed("STUDY_09_energy_panel", ["OWID_ENERGY"], [PROC / "owid_energy_panel.parquet"],
                     OUT, len(pivot),
                     notes="Country-year wide-format energy panel from OWID Energy")
    return OUT


if __name__ == "__main__":
    main()
