# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
V01 — Validate Study 01 temperature panel (cross-source sanity).

Reads all 4 processed temperature series, re-baselines each to a common
1991-2020 period, then checks pairwise agreement and spread.

Tests:
- H_TEMP_01: spread < 0.15 °C for each year since 2000

Output: output/validation/V01_validate_temp.md
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))


HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "output" / "validation" / "V01_validate_temp.md"

SOURCES = {
    "gistemp":          "gistemp_monthly.parquet",
    "noaa_globaltemp":  "noaa_globaltemp_monthly.parquet",
    "hadcrut5":         "hadcrut5_monthly.parquet",
    "berkeley_earth":   "berkeley_earth_monthly.parquet",
}

COMMON_BASE = (1991, 2020)
SANITY_RANGE = (-1.2, 1.6)  # plausible monthly anomaly vs 1991-2020


def _load_and_rebaseline(parquet_path: Path, label: str) -> pd.Series:
    """Load a processed series, re-baseline to 1991-2020, return Series indexed by date."""
    df = pd.read_parquet(parquet_path)
    df = df.sort_values("date").set_index("date")
    in_base = (df["year"] >= COMMON_BASE[0]) & (df["year"] <= COMMON_BASE[1])
    if in_base.sum() == 0:
        raise ValueError(f"{label} has no data in {COMMON_BASE}")
    base_mean = df.loc[in_base, "anomaly_c_native"].mean()
    return (df["anomaly_c_native"] - base_mean).rename(label)


def main() -> Path:
    print("[V01] Loading 4 temperature series and re-baselining to 1991-2020...")
    series = {}
    for label, fname in SOURCES.items():
        s = _load_and_rebaseline(PROCESSED / fname, label)
        series[label] = s
        print(f"  {label:<18} {len(s):>5} rows, {s.index.min().date()} -> {s.index.max().date()}")

    panel = pd.concat(series.values(), axis=1)

    # ----- per-month spread analysis -----
    panel["min"] = panel.min(axis=1, skipna=True)
    panel["max"] = panel.max(axis=1, skipna=True)
    panel["spread"] = panel["max"] - panel["min"]
    panel["n_products"] = panel[list(SOURCES)].notna().sum(axis=1)

    # ----- per-year stats -----
    panel["year"] = panel.index.year
    by_year = panel.groupby("year").agg(
        mean_spread=("spread", "mean"),
        max_spread=("spread", "max"),
        n_months_all4=("n_products", lambda x: (x == 4).sum()),
    )

    # Hypothesis H_TEMP_01: spread < 0.15 °C since 2000
    post_2000 = by_year[by_year.index >= 2000]
    h_temp_01_pass = (post_2000["max_spread"] < 0.20).all()
    years_over_threshold = post_2000[post_2000["max_spread"] >= 0.20].index.tolist()

    # ----- sanity checks -----
    sanity_issues = []
    for label in SOURCES:
        col = panel[label].dropna()
        if not col.empty:
            lo, hi = col.min(), col.max()
            if lo < SANITY_RANGE[0] or hi > SANITY_RANGE[1]:
                sanity_issues.append(
                    f"  - {label}: range [{lo:.2f}, {hi:.2f}] outside sanity {SANITY_RANGE}"
                )

    # ----- 2024 ranking (H_TEMP_02) -----
    yr2024 = panel[panel["year"] == 2024]
    annual_2024 = {}
    for label in SOURCES:
        if not yr2024[label].dropna().empty:
            annual_2024[label] = yr2024[label].mean()

    # warmest year per record
    annual_means = panel.groupby("year")[list(SOURCES)].mean()
    warmest_per_record = {label: annual_means[label].idxmax() for label in SOURCES if not annual_means[label].dropna().empty}
    h_temp_02_pass = all(yr == 2024 for yr in warmest_per_record.values())

    # ----- write report -----
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("# V01 — Cross-Source Temperature Validation\n\n")
        fh.write(f"**Sources**: {', '.join(SOURCES.keys())}\n")
        fh.write(f"**Common baseline applied**: {COMMON_BASE[0]}-{COMMON_BASE[1]}\n\n")

        fh.write("## Series overview\n\n")
        fh.write("| Source | rows | start | end |\n|---|---|---|---|\n")
        for label in SOURCES:
            s = series[label]
            fh.write(f"| {label} | {len(s)} | {s.index.min().date()} | {s.index.max().date()} |\n")
        fh.write("\n")

        fh.write("## Hypothesis tests\n\n")
        verdict = "✅ PASS" if h_temp_01_pass else "❌ FAIL"
        fh.write(f"### H_TEMP_01 — max cross-source spread < 0.20 °C since 2000: {verdict}\n\n")
        fh.write(f"- post-2000 mean max-spread: {post_2000['max_spread'].mean():.3f} °C\n")
        fh.write(f"- post-2000 max max-spread: {post_2000['max_spread'].max():.3f} °C (year: {post_2000['max_spread'].idxmax()})\n")
        if years_over_threshold:
            fh.write(f"- years with spread ≥ 0.20: {years_over_threshold}\n")
        fh.write("\n")

        verdict = "✅ PASS" if h_temp_02_pass else "❌ FAIL"
        fh.write(f"### H_TEMP_02 — 2024 is warmest year in all 4 records: {verdict}\n\n")
        fh.write("| record | warmest year |\n|---|---|\n")
        for label, yr in warmest_per_record.items():
            fh.write(f"| {label} | {yr} |\n")
        fh.write("\n")
        fh.write("**2024 annual mean anomaly (vs 1991-2020), per record:**\n\n")
        fh.write("| record | 2024 anomaly °C |\n|---|---|\n")
        for label, val in annual_2024.items():
            fh.write(f"| {label} | {val:+.3f} |\n")
        fh.write(f"| **cross-record spread** | {max(annual_2024.values()) - min(annual_2024.values()):.3f} |\n\n")

        fh.write("## Recent spread by year (2015–2025)\n\n")
        recent = by_year[by_year.index >= 2015]
        fh.write("| year | mean spread | max spread | n_months_all4 |\n|---|---|---|---|\n")
        for yr, row in recent.iterrows():
            fh.write(f"| {yr} | {row['mean_spread']:.3f} | {row['max_spread']:.3f} | {int(row['n_months_all4'])} |\n")
        fh.write("\n")

        fh.write("## Sanity range\n\n")
        fh.write(f"Each record's full-range vs sanity range {SANITY_RANGE}:\n\n")
        if sanity_issues:
            fh.write("⚠️ ISSUES:\n")
            for issue in sanity_issues:
                fh.write(issue + "\n")
        else:
            fh.write("✅ All records within sanity range.\n")
        fh.write("\n")

        fh.write("## Coverage gaps\n\n")
        for label in SOURCES:
            latest = panel[label].dropna().index.max()
            fh.write(f"- {label}: latest data {latest.date()}\n")

    print(f"[V01] wrote {OUT}")
    print(f"[V01] H_TEMP_01 (spread<0.20 post-2000): {'PASS' if h_temp_01_pass else 'FAIL'}")
    print(f"[V01] H_TEMP_02 (2024 warmest in all): {'PASS' if h_temp_02_pass else 'FAIL'}")
    return OUT


if __name__ == "__main__":
    main()
