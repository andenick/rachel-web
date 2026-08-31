# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P40 — Process NSIDC daily sea ice extent (NH + SH) to monthly + annual panel."""
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed

HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"


def parse(path: Path, hemisphere: str) -> pd.DataFrame:
    df = pd.read_csv(path, skiprows=2, header=None,
                      names=["year", "month", "day", "extent_km2", "missing", "source"],
                      na_values=["-9999.00"])
    df = df.dropna(subset=["extent_km2"])
    df["extent_km2"] = pd.to_numeric(df["extent_km2"], errors="coerce")  # NSIDC v4: already in millions of km^2 (keep as such; column name kept for parity)
    df["date"] = pd.to_datetime(
        df["year"].astype(str) + "-" + df["month"].astype(str).str.zfill(2) + "-" + df["day"].astype(str).str.zfill(2),
        errors="coerce", utc=True)
    df = df.dropna(subset=["date", "extent_km2"])
    df["hemisphere"] = hemisphere
    return df[["date", "year", "month", "hemisphere", "extent_km2"]]


def main() -> Path:
    raw_dir = HERE / "data" / "raw" / "nsidc_seaice"
    nh_file = sorted(raw_dir.glob("N_seaice_extent_daily_v4_*.csv"))[-1]
    sh_file = sorted(raw_dir.glob("S_seaice_extent_daily_v4_*.csv"))[-1]
    nh = parse(nh_file, "NH")
    sh = parse(sh_file, "SH")
    daily = pd.concat([nh, sh], ignore_index=True).sort_values(["hemisphere", "date"]).reset_index(drop=True)

    # Monthly mean per hemisphere
    daily["yyyymm"] = daily["date"].dt.to_period("M").dt.to_timestamp()
    monthly = daily.groupby(["hemisphere", "yyyymm"]).agg(
        extent_km2_mean=("extent_km2", "mean"),
        extent_km2_min=("extent_km2", "min"),
        extent_km2_max=("extent_km2", "max"),
        n_days=("extent_km2", "count"),
    ).reset_index().rename(columns={"yyyymm": "date"})
    monthly["year"] = monthly["date"].dt.year
    monthly["month"] = monthly["date"].dt.month

    # Annual min/max per hemisphere (sea ice min = NH Sept, SH Feb; max NH Mar, SH Sept)
    annual = daily.groupby(["hemisphere", "year"]).agg(
        annual_min_km2=("extent_km2", "min"),
        annual_max_km2=("extent_km2", "max"),
        n_days=("extent_km2", "count"),
    ).reset_index()
    annual = annual[annual["n_days"] >= 350]  # require ~complete year

    monthly = attach_provenance_columns(monthly, source_ids=["NSIDC_SEAICE_INDEX"])
    annual = attach_provenance_columns(annual, source_ids=["NSIDC_SEAICE_INDEX"])

    PROC.mkdir(parents=True, exist_ok=True)
    out_monthly = PROC / "nsidc_seaice_monthly.parquet"
    out_annual = PROC / "nsidc_seaice_annual.parquet"
    monthly.to_parquet(out_monthly, index=False)
    annual.to_parquet(out_annual, index=False)
    print(f"[P40] wrote {out_monthly} ({len(monthly):,} rows)")
    print(f"[P40] wrote {out_annual} ({len(annual):,} rows)")

    # Headline checks
    for hem in ["NH", "SH"]:
        recent = annual[(annual["hemisphere"] == hem) & (annual["year"] >= 2020)]
        print(f"[P40] {hem} 2020-recent annual min: mean={recent['annual_min_km2'].mean():.2f} M km^2")

    stamp_processed("nsidc_seaice_monthly", ["NSIDC_SEAICE_INDEX"], [nh_file, sh_file], out_monthly, len(monthly))
    stamp_processed("nsidc_seaice_annual", ["NSIDC_SEAICE_INDEX"], [nh_file, sh_file], out_annual, len(annual))
    return out_monthly


if __name__ == "__main__":
    main()
