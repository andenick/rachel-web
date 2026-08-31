# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
M01 — Merge Study 01 4-source temperature ensemble panel.

Takes 4 processed monthly series (different native baselines), re-baselines
each to common 1991-2020 AND 1850-1900 (IPCC pre-industrial), computes
ensemble statistics, writes the unified panel.

Output: data/merged/STUDY_01_temp_panel.parquet
Schema:
    date                  datetime64[ns, UTC]   month start
    year, month           int
    gistemp_1991_2020     float   anomaly °C vs 1991-2020
    noaa_gt_1991_2020     float
    hadcrut5_1991_2020    float
    best_1991_2020        float
    ensemble_mean_1991_2020   float   mean of available products
    ensemble_min_1991_2020    float
    ensemble_max_1991_2020    float
    ensemble_spread_1991_2020 float   max - min
    n_products            int     1 to 4
    anomaly_vs_pi_1850_1900   float   ensemble_mean re-baselined to 1850-1900
    source_id, extracted_at, processed_at
"""

from __future__ import annotations
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.provenance import stamp_processed, attach_provenance_columns


HERE = Path(__file__).resolve().parent.parent
PROCESSED = HERE / "data" / "processed"
OUT = HERE / "data" / "merged" / "STUDY_01_temp_panel.parquet"

SOURCES = {
    "gistemp":          ("gistemp_monthly.parquet",          "GISTEMP"),
    "noaa_globaltemp":  ("noaa_globaltemp_monthly.parquet",  "NOAA_GLOBALTEMP"),
    "hadcrut5":         ("hadcrut5_monthly.parquet",         "HADCRUT5"),
    "berkeley_earth":   ("berkeley_earth_monthly.parquet",   "BERKELEY_EARTH"),
}

BASE_MODERN = (1991, 2020)
BASE_PI = (1850, 1900)


def _load_series(parquet_path: Path) -> pd.Series:
    df = pd.read_parquet(parquet_path).sort_values("date")
    return df.set_index("date")["anomaly_c_native"]


def _rebaseline(s: pd.Series, base: tuple[int, int]) -> pd.Series:
    """Shift series so mean over base window = 0."""
    in_base = (s.index.year >= base[0]) & (s.index.year <= base[1])
    if in_base.sum() == 0:
        raise ValueError(f"No data in baseline {base}")
    mean = s[in_base].mean()
    return s - mean


def main() -> Path:
    print("[M01] Loading 4 processed series...")
    raw_series = {}
    for label, (fname, _src_id) in SOURCES.items():
        s = _load_series(PROCESSED / fname)
        raw_series[label] = s
        print(f"  {label:<18} {len(s):>5} rows, {s.index.min().date()} -> {s.index.max().date()}")

    # Re-baseline each to 1991-2020
    print(f"[M01] Re-baselining to {BASE_MODERN[0]}-{BASE_MODERN[1]}...")
    rebased_modern = {f"{lbl}_1991_2020": _rebaseline(s, BASE_MODERN)
                       for lbl, s in raw_series.items()}
    panel = pd.concat(rebased_modern.values(), axis=1)
    panel.columns = list(rebased_modern.keys())

    # Ensemble stats per month
    member_cols = list(rebased_modern.keys())
    panel["ensemble_mean_1991_2020"] = panel[member_cols].mean(axis=1, skipna=True)
    panel["ensemble_min_1991_2020"] = panel[member_cols].min(axis=1, skipna=True)
    panel["ensemble_max_1991_2020"] = panel[member_cols].max(axis=1, skipna=True)
    panel["ensemble_spread_1991_2020"] = panel["ensemble_max_1991_2020"] - panel["ensemble_min_1991_2020"]
    panel["n_products"] = panel[member_cols].notna().sum(axis=1)

    # Now re-baseline ensemble mean to PI (1850-1900)
    # We do this by computing the shift between PI and 1991-2020 means using
    # records that have PI coverage. All 4 have 1850-1900 coverage.
    # The shift is (mean over PI of native) - (mean over 1991-2020 of native),
    # but since each is rebased to 1991-2020 = 0, the value at PI ≈ delta.
    ensemble_native_for_pi_shift = panel["ensemble_mean_1991_2020"]
    pi_mask = (panel.index.year >= BASE_PI[0]) & (panel.index.year <= BASE_PI[1])
    if pi_mask.sum() == 0:
        raise ValueError("No data in PI baseline 1850-1900")
    pi_mean = ensemble_native_for_pi_shift[pi_mask].mean()
    panel["anomaly_vs_pi_1850_1900"] = panel["ensemble_mean_1991_2020"] - pi_mean

    # Date / year / month convenience columns
    panel = panel.reset_index()
    panel["year"] = panel["date"].dt.year
    panel["month"] = panel["date"].dt.month

    # Reorder columns
    col_order = (
        ["date", "year", "month"]
        + member_cols
        + ["ensemble_mean_1991_2020", "ensemble_min_1991_2020",
           "ensemble_max_1991_2020", "ensemble_spread_1991_2020",
           "n_products", "anomaly_vs_pi_1850_1900"]
    )
    panel = panel[col_order]

    panel = attach_provenance_columns(panel, source_ids=[s[1] for s in SOURCES.values()])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(OUT, index=False)
    print(f"[M01] wrote {OUT}  ({len(panel):,} rows)")

    # Quick summary print
    recent = panel[panel["year"] >= 2024]
    if not recent.empty:
        avg_recent = recent["anomaly_vs_pi_1850_1900"].mean()
        print(f"[M01] 2024+ mean anomaly vs 1850-1900: {avg_recent:+.3f} °C")
        latest = panel.iloc[-1]
        print(f"[M01] latest month ({latest['date'].date()}): "
              f"ensemble_mean = {latest['ensemble_mean_1991_2020']:+.3f} °C vs 1991-2020, "
              f"{latest['anomaly_vs_pi_1850_1900']:+.3f} °C vs PI, "
              f"spread = {latest['ensemble_spread_1991_2020']:.3f} °C, "
              f"n_products = {int(latest['n_products'])}")

    stamp_processed(
        series_id="STUDY_01_temp_panel",
        source_ids=[s[1] for s in SOURCES.values()],
        in_paths=[PROCESSED / fname for fname, _ in SOURCES.values()],
        out_path=OUT,
        n_rows=len(panel),
        notes=f"4-source ensemble, re-baselined to {BASE_MODERN} and {BASE_PI}; min/median/max envelope",
    )
    return OUT


if __name__ == "__main__":
    main()
