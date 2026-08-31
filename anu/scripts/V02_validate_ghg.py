# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""V02 — Validate Study 02 GHG panel (sanity ranges + MLO/Global CO2 consistency)."""
from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))


HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"
OUT = HERE / "output" / "validation" / "V02_validate_ghg.md"

SERIES = {
    "noaa_mlo_co2_monthly":     ("CO2",  "ppm", (280, 500)),
    "noaa_global_co2_monthly":  ("CO2",  "ppm", (280, 500)),
    "noaa_global_ch4_monthly":  ("CH4",  "ppb", (1500, 2100)),
    "noaa_global_n2o_monthly":  ("N2O",  "ppb", (280, 360)),
}


def main() -> Path:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    issues = []
    for series, (species, units, (lo, hi)) in SERIES.items():
        p = PROC / f"{series}.parquet"
        df = pd.read_parquet(p)
        latest = df.iloc[-1]
        rows.append({
            "series": series,
            "n_rows": len(df),
            "start": df["date"].min().date().isoformat(),
            "end": df["date"].max().date().isoformat(),
            "latest": f"{latest['average']:.2f} {units}",
            "min": f"{df['average'].min():.2f}",
            "max": f"{df['average'].max():.2f}",
        })
        if df["average"].min() < lo or df["average"].max() > hi:
            issues.append(f"  - {series}: range [{df['average'].min():.2f}, {df['average'].max():.2f}] outside sanity {[lo, hi]}")

    # MLO vs Global CO2 consistency (overlap period)
    mlo = pd.read_parquet(PROC / "noaa_mlo_co2_monthly.parquet")[["date", "average"]].rename(columns={"average": "mlo_co2"})
    glo = pd.read_parquet(PROC / "noaa_global_co2_monthly.parquet")[["date", "average"]].rename(columns={"average": "global_co2"})
    merged = mlo.merge(glo, on="date", how="inner")
    merged["diff"] = merged["mlo_co2"] - merged["global_co2"]
    diff_mean = merged["diff"].mean()
    diff_std = merged["diff"].std()
    diff_check = "✅" if abs(diff_mean) < 5.0 else "⚠️"

    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write("# V02 — Atmospheric GHG Validation\n\n")
        fh.write("## Series summary\n\n")
        fh.write("| series | n_rows | start | end | latest | min | max |\n|---|---|---|---|---|---|---|\n")
        for r in rows:
            fh.write(f"| {r['series']} | {r['n_rows']} | {r['start']} | {r['end']} | {r['latest']} | {r['min']} | {r['max']} |\n")
        fh.write("\n")
        fh.write("## Sanity range check\n\n")
        if issues:
            fh.write("⚠️ ISSUES:\n" + "\n".join(issues) + "\n")
        else:
            fh.write("✅ All series within expected ranges (CO2 [280,500] ppm, CH4 [1500,2100] ppb, N2O [280,360] ppb).\n")
        fh.write("\n")
        fh.write("## MLO vs Global CO2 consistency\n\n")
        fh.write(f"- Overlap months: **{len(merged)}** ({merged['date'].min().date()} → {merged['date'].max().date()})\n")
        fh.write(f"- Mean (MLO − Global): **{diff_mean:+.3f} ppm** (std {diff_std:.3f}) {diff_check}\n")
        fh.write(f"- Expected: MLO slightly > Global by ~1-2 ppm due to NH source dominance + altitude\n")
        fh.write("\n")
        fh.write("## Sentinel handling\n\n")
        for series in SERIES:
            df = pd.read_parquet(PROC / f"{series}.parquet")
            null_avg = df["average"].isna().sum()
            fh.write(f"- {series}: {null_avg} null values in `average` after sentinel filter\n")

    print(f"[V02] wrote {OUT}")
    print(f"[V02] MLO-Global diff: {diff_mean:+.3f} +/- {diff_std:.3f} ppm")
    print(f"[V02] sanity issues: {len(issues)}")
    return OUT


if __name__ == "__main__":
    main()
