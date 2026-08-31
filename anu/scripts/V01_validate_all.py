# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""Validate all processed parquet files and produce a quality report."""
import sys
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime, timezone

PROC = Path(__file__).resolve().parents[1] / "data" / "processed"
OUT = Path(__file__).resolve().parents[1] / "output"
OUT.mkdir(parents=True, exist_ok=True)

def validate_file(path):
    """Return (name, status, details) for a single parquet file."""
    try:
        df = pd.read_parquet(path)
    except Exception as e:
        return (path.stem, "CORRUPT", str(e)[:100])
    
    issues = []
    stats = {"rows": len(df), "cols": len(df.columns)}
    
    if len(df) == 0:
        return (path.stem, "EMPTY", "zero rows")
    
    # Check for common time columns
    time_col = None
    for c in ["date", "year", "time", "month"]:
        if c in df.columns:
            time_col = c
            break
    if time_col is None:
        issues.append("no time column found")
    else:
        stats["time_col"] = time_col
        if time_col == "date":
            stats["date_min"] = str(df["date"].min())
            stats["date_max"] = str(df["date"].max())
            stats["date_range_yrs"] = round((df["date"].max() - df["date"].min()).days / 365.25, 1)
        elif time_col == "year":
            stats["year_min"] = int(df["year"].min())
            stats["year_max"] = int(df["year"].max())
    
    # Check for missing values
    for c in df.columns[:10]:  # first 10 cols
        pct_null = df[c].isna().mean() * 100
        if pct_null > 50:
            issues.append(f"{c}: {pct_null:.0f}% null")
    
    # Check for suspiciously constant columns
    for c in df.select_dtypes(include=[np.number]).columns[:10]:
        if df[c].nunique() <= 1 and len(df) > 10:
            issues.append(f"{c}: constant ({df[c].iloc[0]})")
    
    if issues:
        return (path.stem, "WARN", "; ".join(issues), stats)
    return (path.stem, "OK", None, stats)


def validate_all():
    files = sorted(PROC.glob("*.parquet"))
    if not files:
        print("No parquet files found in data/processed/")
        return
    
    results = []
    for f in files:
        name, status, detail, *rest = validate_file(f)
        stats = rest[0] if rest else {}
        results.append((name, status, detail, stats))
    
    ok = [r for r in results if r[1] == "OK"]
    warn = [r for r in results if r[1] == "WARN"]
    fail = [r for r in results if r[1] not in ("OK", "WARN")]
    
    print(f"\n  VALIDATION RESULTS: {len(ok)} OK, {len(warn)} WARN, {len(fail)} FAIL")
    print(f"  {'='*60}\n")
    
    for name, status, detail, stats in results:
        marker = {"OK": "+", "WARN": "!", "EMPTY": "-", "CORRUPT": "X"}.get(status, "?")
        row_info = ""
        if "rows" in stats:
            row_info = f"{stats['rows']:,} rows"
            if "date_range_yrs" in stats:
                row_info += f", {stats['date_range_yrs']} yrs"
            elif "year_min" in stats:
                row_info += f", {stats['year_min']}-{stats['year_max']}"
        print(f"  [{marker}] {name:<45} {row_info}")
        if detail:
            print(f"       {detail}")
    
    # Summary
    total_rows = sum(r[3].get("rows", 0) for r in results)
    print(f"\n  Total: {len(results)} datasets, {total_rows:,} rows\n")
    
    # Summary
    total_rows = sum(r[3].get("rows", 0) for r in results)
    print(f"\n  Total: {len(results)} datasets, {total_rows:,} rows\n")
    
    return results


def merge_temp_panel():
    """Build STUDY_01 temperature panel from all available records."""
    records = []
    for key, name in [
        ("gistemp", "GISTEMP"),
        ("noaa_globaltemp", "NOAA_GlobalTemp"),
        ("hadcrut5", "HadCRUT5"),
        ("berkeley_earth", "Berkeley_Earth"),
        ("uah_tlt", "UAH_TLT"),
        ("rss_tlt", "RSS_TLT"),
        ("crutem5", "CRUTEM5"),
        ("cowtan_way", "Cowtan_Way"),
        ("ncep_r1_air", "NCEP_R1"),
    ]:
        candidates = sorted(PROC.glob(f"{key}*.parquet"))
        if candidates:
            df = pd.read_parquet(candidates[0])
            # Find temp column
            temp_cols = [c for c in df.columns if c not in ("date", "year", "month", "source_id")]
            if temp_cols and "date" in df.columns:
                df = df[["date", temp_cols[0]]].copy()
                df.columns = ["date", name]
                df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
                records.append(df.set_index("date"))
    
    if not records:
        print("No temperature records found")
        return None
    
    panel = pd.concat(records, axis=1).reset_index()
    panel["year"] = panel["date"].dt.year
    panel["month"] = panel["date"].dt.month
    
    out = OUT / "STUDY_01_temp_panel.parquet"  # deployed-schema panel: 9 members, native baselines
    panel.to_parquet(out, index=False)
    print(f"  Built STUDY_01 panel: {len(panel)} months x {len(records)} records -> {out}")
    return panel


if __name__ == "__main__":
    results = validate_all()
    
    # Merge temp panel
    print()
    merge_temp_panel()
    
    # Save validation report
    report_md = OUT / "VALIDATION_REPORT.md"
    with open(report_md, "w") as f:
        f.write(f"# Rachel Validation Report\n\n")
        f.write(f"Generated: {datetime.now(timezone.utc).isoformat()}\n\n")
        f.write(f"| Status | Dataset | Rows | Details |\n")
        f.write(f"|--------|---------|------|--------|\n")
        for name, status, detail, stats in results:
            row_info = f"{stats.get('rows', 0):,}" if stats else "-"
            det = detail or ""
            f.write(f"| {status} | {name} | {row_info} | {det} |\n")
    
    print(f"\n  Report: {report_md}")