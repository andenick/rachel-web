# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P13 — Process NOAA global mean monthly N2O -> tidy parquet."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _noaa_ghg_parser import find_latest_raw, parse_noaa_monthly, write_processed


def main() -> Path:
    raw = find_latest_raw("noaa_global_n2o", "n2o_mm_gl_*.csv")
    print(f"[P13] reading {raw.name}")
    df = parse_noaa_monthly(raw)
    print(f"[P13] {len(df):,} rows, {df['date'].min().date()} -> {df['date'].max().date()}; latest N2O={df['average'].iloc[-1]:.2f} ppb")
    out = write_processed(df, "NOAA_GLOBAL_N2O", "noaa_global_n2o_monthly", raw, "ppb", "N2O")
    print(f"[P13] wrote {out}")
    return out


if __name__ == "__main__":
    main()
