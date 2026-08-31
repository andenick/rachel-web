# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
L64 -- Load Global Carbon Project (GCP) Carbon Budget 2024 (CSVs).

Source: GCP Carbon Budget 2024 Data Supplement, XD04
Primary: ICOS Carbon Portal (doi:10.18160/gcp-2024, meta.icos-cp.eu)
Download: Zenodo mirrors for direct CSV access

Three datasets:
  1. Global Carbon Budget 2024 v1.0 (CSV)  -- global budget overview
  2. National Fossil Carbon Emissions 2024 (CSV) -- country fossil CO2
  3. ICOS Excel workbook (Global_Carbon_Budget_2024v1.1.xlsx) -- requires
     browser-based license acceptance on ICOS portal

URL fixed 2026-07-04: zenodo.org/records/13968761 deleted; GCP data moved
to ICOS Carbon Portal. Direct download uses Zenodo-mirrored CSVs for the
global budget and national emissions. Full Excel workbook from ICOS requires
manual download.
"""

from __future__ import annotations
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_download_to_file
from utils.provenance import stamp_extraction
from utils.sources import SOURCES


SOURCE_ID = "GCP_CARBON_BUDGET"

# GCP Carbon Budget 2024 -- globally aggregated budget CSV (Zenodo mirror)
# Full Excel workbook (v1.1) is on ICOS portal: https://data.icos-cp.eu/
#   objects?ids=["3ouh1IWooae1ZhCym8El-C35"]&fileName=... (requires license acceptance)
GCP_BUDGET_CSV_URL = (
    "https://zenodo.org/records/16367993/files/"
    "Global_Carbon_Budget_2024_v1.0.csv"
)

# GCP National Fossil CO2 Emissions 2024v18 (MtCO2 flat CSV, Zenodo)
GCP_FOSSIL_CSV_URL = (
    "https://zenodo.org/records/14106218/files/"
    "GCB2024v18_MtCO2_flat.csv"
)


def main() -> Path:
    src = SOURCES[SOURCE_ID]
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "gcp_carbon_budget"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_tag = dt.date.today().strftime("%Y%m%d")

    # Download global budget CSV
    budget_path = out_dir / f"gcp_budget_2024_{date_tag}.csv"
    print(f"[L64] GET {GCP_BUDGET_CSV_URL}")
    http_download_to_file(
        GCP_BUDGET_CSV_URL, budget_path,
        timeout=300,
        expected_min_bytes=1_000,
    )
    n_budget = budget_path.stat().st_size
    print(f"[L64] global budget: {budget_path.name} ({n_budget:,} bytes)")

    # Download national fossil CO2 emissions
    fossil_path = out_dir / f"gcp_fossil_emissions_2024_{date_tag}.csv"
    print(f"[L64] GET {GCP_FOSSIL_CSV_URL}")
    http_download_to_file(
        GCP_FOSSIL_CSV_URL, fossil_path,
        timeout=600,
        expected_min_bytes=100_000,
    )
    n_fossil = fossil_path.stat().st_size
    print(f"[L64] national fossil: {fossil_path.name} ({n_fossil:,} bytes)")

    n_bytes = n_budget + n_fossil

    stamp_extraction(
        source_id=SOURCE_ID,
        url=GCP_BUDGET_CSV_URL,
        out_path=budget_path,
        n_bytes=n_bytes,
        md5=None,
        notes="GCP Carbon Budget 2024 v1.0 (global budget + national fossil CO2). "
              "Full Excel workbook available on ICOS portal "
              "(https://meta.icos-cp.eu/objects/3ouh1IWooae1ZhCym8El-C35) "
              "but requires browser-based license acceptance. "
              f"Files: gcp_budget (global, {n_budget:,} bytes), "
              f"gcp_fossil (national, {n_fossil:,} bytes).",
    )
    return budget_path


if __name__ == "__main__":
    main()