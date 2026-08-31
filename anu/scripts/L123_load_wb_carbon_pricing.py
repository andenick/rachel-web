# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""L123 — World Bank Carbon Pricing Dashboard API (fall back to OWID if API fails)."""
from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils import auth  # noqa
from utils.download import http_get_bytes, md5_of_file
from utils.provenance import stamp_extraction

SOURCE_ID = "WB_CARBON_PRICING"
URLS = [
    # DataHub mirror (Open Knowledge Foundation) — reliable direct CSV
    "https://datahub.io/climate-and-environment/carbon-pricing/_r/-/data/carbon-pricing-initiatives.csv",
    # WB Carbon Pricing Dashboard API (Cloudflare-gated as of 2026-07 — 403 from curl)
    # "https://carbonpricingdashboard.worldbank.org/api/data/cpd_initiatives",
    # Old XLSX download (403 Forbidden / Cloudflare challenge as of 2026-07)
    # "https://carbonpricingdashboard.worldbank.org/sites/default/files/download_data_05_2026.xlsx",
]


def main() -> Path:
    out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "wb_carbon_pricing"
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = dt.date.today().strftime("%Y%m%d")
    succeeded = []
    for url in URLS:
        ext = ".xlsx" if url.endswith(".xlsx") else (".json" if url.endswith("initiatives") else ".csv")
        fn = url.split("/")[-1].split("?")[0]
        out_path = out_dir / f"{fn}_{tag}{ext if not fn.endswith(ext) else ''}"
        try:
            print(f"[L123] GET {url}")
            raw = http_get_bytes(url)
            out_path.write_bytes(raw)
            md5 = md5_of_file(out_path)
            print(f"[L123]   saved {out_path}  ({out_path.stat().st_size:,} bytes)")
            stamp_extraction(SOURCE_ID, url, out_path, n_bytes=out_path.stat().st_size, md5=md5)
            succeeded.append(out_path)
        except Exception as e:
            print(f"[L123]   FAILED: {e}")
    return succeeded[0] if succeeded else None


if __name__ == "__main__":
    main()
