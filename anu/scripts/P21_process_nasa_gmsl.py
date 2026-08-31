# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""P21 — Process NASA-SSH GMSL indicator (HDR-prefixed time series)."""
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from utils.provenance import attach_provenance_columns, stamp_processed

HERE = Path(__file__).resolve().parent.parent


def main() -> Path:
    raw = sorted((HERE / "data" / "raw" / "nasa_gmsl").glob("gmsl_indicator_*.txt"))[-1]
    print(f"[P21] reading {raw.name}")
    # Strip HDR-prefixed lines, parse rest as whitespace data
    text = raw.read_text(encoding="latin-1")
    data_lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("HDR")]
    # NO header row in NASA GMSL — columns are positional: decimal_year, gmsl_cm, gmsl_60d_smoothed_cm
    rows = []
    for ln in data_lines:
        parts = ln.split()
        if len(parts) >= 2:
            try:
                rows.append([float(p) for p in parts])
            except ValueError:
                continue
    cols = ["decimal_year", "gmsl_cm", "gmsl_smoothed_cm"][: len(rows[0])]
    df = pd.DataFrame(rows, columns=cols)
    # Convert decimal year to date
    if "decimal_year" in df.columns:
        df["year"] = df["decimal_year"].astype(int)
        df["frac"] = df["decimal_year"] - df["year"]
        df["date"] = pd.to_datetime(df["year"].astype(str) + "-01-01", utc=True) + pd.to_timedelta(df["frac"] * 365.25, unit="D")
    elif "year" in df.columns and "month" in df.columns:
        df["date"] = pd.to_datetime(df["year"].astype(str) + "-" + df["month"].astype(int).astype(str).str.zfill(2) + "-01", utc=True)
    else:
        # Best effort: first column is decimal year
        df["date"] = pd.to_datetime(df.iloc[:, 0].astype(int).astype(str) + "-01-01", utc=True) + pd.to_timedelta((df.iloc[:, 0] - df.iloc[:, 0].astype(int)) * 365.25, unit="D")

    print(f"[P21] parsed {len(df)} rows; columns: {df.columns.tolist()}")
    df = attach_provenance_columns(df, source_ids=["NASA_GMSL"])
    out_path = HERE / "data" / "processed" / "nasa_gmsl.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P21] wrote {out_path} ({len(df)} rows)")
    if "gmsl_cm" in df.columns or "GMSL" in df.columns or "gmsl" in [c.lower() for c in df.columns]:
        gmsl_col = next((c for c in df.columns if "gmsl" in c.lower() and "smoothed" not in c.lower()), None)
        if gmsl_col is None:
            gmsl_col = next((c for c in df.columns if "gmsl" in c.lower()), None)
        if gmsl_col:
            print(f"[P21] GMSL latest 5:")
            print(df[["date", gmsl_col]].tail(5).to_string(index=False))
    stamp_processed("nasa_gmsl", ["NASA_GMSL"], [raw], out_path, len(df),
                     notes="NASA-SSH GMSL indicator from PO.DAAC; centimeters vs 1993 mean")
    return out_path


if __name__ == "__main__":
    main()
