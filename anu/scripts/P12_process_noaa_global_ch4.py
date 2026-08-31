# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P12 — Process NOAA global mean monthly CH4 -> tidy parquet."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _noaa_ghg_parser import find_latest_raw, parse_noaa_monthly, write_processed


def main() -> Path:
    raw = find_latest_raw("noaa_global_ch4", "ch4_mm_gl_*.csv")
    print(f"[P12] reading {raw.name}")
    df = parse_noaa_monthly(raw)
    print(f"[P12] {len(df):,} rows, {df['date'].min().date()} -> {df['date'].max().date()}; latest CH4={df['average'].iloc[-1]:.2f} ppb")
    out = write_processed(df, "NOAA_GLOBAL_CH4", "noaa_global_ch4_monthly", raw, "ppb", "CH4")
    print(f"[P12] wrote {out}")
    return out


if __name__ == "__main__":
    main()
