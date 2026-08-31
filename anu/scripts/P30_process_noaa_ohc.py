# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P30 — Process NOAA NCEI World Ocean Heat Content 0-2000m annual time series."""
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed

HERE = Path(__file__).resolve().parent.parent
PROC = HERE / "data" / "processed"


def main() -> Path:
    raw = sorted((HERE / "data" / "raw" / "noaa_ohc").glob("ohc_*.dat"))[-1]
    print(f"[P30] reading {raw.name}")
    # Whitespace-delimited; header on line 1
    df = pd.read_csv(raw, sep=r"\s+")
    # Columns as in raw: YEAR, WO, WOse, NH, NHse, SH, SHse (case preserved)
    df.columns = [c.strip() for c in df.columns]
    df["year"] = df["YEAR"].astype(int)
    out = df[["year", "WO", "WOse", "NH", "NHse", "SH", "SHse"]].rename(columns={
        "WO": "ohc_world_10e22J", "WOse": "ohc_world_se",
        "NH": "ohc_nh_10e22J", "NHse": "ohc_nh_se",
        "SH": "ohc_sh_10e22J", "SHse": "ohc_sh_se",
    })
    # NOAA OHC values are in 10^22 J = 10 ZJ. Convert to ZJ for friendlier display.
    for c in ["ohc_world_10e22J", "ohc_nh_10e22J", "ohc_sh_10e22J"]:
        out[c.replace("_10e22J", "_zj")] = out[c] * 10

    out = attach_provenance_columns(out, source_ids=["NOAA_OHC"])
    out_path = PROC / "noaa_ohc_annual.parquet"
    out.to_parquet(out_path, index=False)
    print(f"[P30] wrote {out_path} ({len(out)} rows, {out['year'].min()}-{out['year'].max()})")
    recent = out[out["year"] >= 2020]
    print(f"[P30] WORLD OHC recent (ZJ vs 1955-2006 baseline):")
    print(recent[["year", "ohc_world_zj", "ohc_world_se"]].to_string(index=False))

    stamp_processed("noaa_ohc_annual", ["NOAA_OHC"], [raw], out_path, len(out),
                     notes="0-2000m World Ocean Heat Content annual; values × 10 to give ZJ")
    return out_path


if __name__ == "__main__":
    main()
