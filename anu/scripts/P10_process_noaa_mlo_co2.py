# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P10 — Process NOAA Mauna Loa monthly CO2 -> tidy parquet."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _noaa_ghg_parser import find_latest_raw, parse_noaa_monthly, write_processed


def main() -> Path:
    raw = find_latest_raw("noaa_mlo_co2", "co2_mm_mlo_*.csv")
    print(f"[P10] reading {raw.name}")
    df = parse_noaa_monthly(raw)
    print(f"[P10] {len(df):,} rows, {df['date'].min().date()} -> {df['date'].max().date()}; latest CO2={df['average'].iloc[-1]:.2f} ppm")
    out = write_processed(df, "NOAA_MLO_CO2", "noaa_mlo_co2_monthly", raw, "ppm", "CO2")
    print(f"[P10] wrote {out}")
    return out


if __name__ == "__main__":
    main()
