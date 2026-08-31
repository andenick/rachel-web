# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""V07 — Validate Study 07: cross-source country emissions reconciliation.

Compares OWID and PRIMAP for top-20 emitters in 2020 (most-recent year both cover).
Reports per-country discrepancy. Used to flag inventories that disagree materially.
"""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"
OUT = HERE / "output" / "validation" / "V07_validate_emissions.md"


def main() -> Path:
    owid = pd.read_parquet(PROC / "owid_co2_panel.parquet")
    primap = pd.read_parquet(PROC / "primap_hist_panel.parquet")

    # OWID fossil CO2 by country, 2020 (Mt CO2)
    o2020 = owid[(owid["indicator"] == "co2") & (owid["year"] == 2020)
                  & owid["iso3"].str.len().eq(3)][["iso3", "value"]].rename(columns={"value": "owid_co2_mt"})

    # PRIMAP scenario=HISTCR, gas=CO2, category=0 (total CO2), 2020, in Gg -> Mt = /1000
    p2020 = primap[(primap["scenario"] == "HISTCR") & (primap["gas"] == "CO2")
                   & (primap["category"] == "0") & (primap["year"] == 2020)
                   & primap["iso3"].str.len().eq(3)][["iso3", "value_gg"]].copy()
    p2020["primap_co2_mt"] = p2020["value_gg"] / 1000.0
    p2020 = p2020[["iso3", "primap_co2_mt"]]

    merged = o2020.merge(p2020, on="iso3", how="inner")
    merged["diff_mt"] = merged["owid_co2_mt"] - merged["primap_co2_mt"]
    merged["pct_diff"] = 100 * (merged["owid_co2_mt"] - merged["primap_co2_mt"]) / merged["primap_co2_mt"]

    # Top 20 by OWID
    top20 = merged.sort_values("owid_co2_mt", ascending=False).head(20).reset_index(drop=True)

    big_diff = (top20["pct_diff"].abs() > 10).sum()
    huge_diff = (top20["pct_diff"].abs() > 30).sum()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("# V07 — Country Emissions Cross-Source Validation\n\n")
        fh.write("**Sources compared**: OWID `co2` (fossil CO2, Mt) vs PRIMAP-hist HISTCR cat=0 CO2 (Gg → Mt)\n")
        fh.write("**Year**: 2020 (most recent both cover fully)\n\n")
        fh.write("## Top 20 emitters — OWID vs PRIMAP\n\n")
        fh.write("| Rank | ISO3 | OWID (Mt) | PRIMAP (Mt) | Diff (Mt) | Diff % |\n|---|---|---|---|---|---|\n")
        for i, row in top20.iterrows():
            fh.write(f"| {i+1} | {row['iso3']} | {row['owid_co2_mt']:.1f} | {row['primap_co2_mt']:.1f} | {row['diff_mt']:+.1f} | {row['pct_diff']:+.1f}% |\n")
        fh.write("\n")
        fh.write("## Reconciliation summary\n\n")
        fh.write(f"- Countries where |diff| > 10%: **{big_diff}** of 20\n")
        fh.write(f"- Countries where |diff| > 30%: **{huge_diff}** of 20\n")
        fh.write(f"- Mean abs %-diff: {top20['pct_diff'].abs().mean():.1f}%\n")
        fh.write(f"- Median abs %-diff: {top20['pct_diff'].abs().median():.1f}%\n\n")
        if huge_diff > 0:
            fh.write("⚠️ Some countries diverge significantly. Likely causes: PRIMAP HISTCR uses country-reported data while OWID uses Global Carbon Project; sector definitions may differ (e.g., bunkers, cement); PRIMAP cat=0 may exclude some sources.\n")
        else:
            fh.write("✅ Inventories broadly agree (no countries diverge by >30%).\n")

    print(f"[V07] wrote {OUT}")
    print(f"[V07] mean abs %-diff (top 20): {top20['pct_diff'].abs().mean():.1f}%, {big_diff} countries > 10%, {huge_diff} > 30%")
    return OUT


if __name__ == "__main__":
    main()
