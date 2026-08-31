# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
P51 -- Process AGAGE monthly mean halocarbons (NASA LaRC mirror).

Input:  data/raw/agage/agage_index_<date>.html
Output: data/processed/agage_halocarbons_monthly.parquet

The AGAGE data consists of multiple TXT files, one per compound per station
or one per compound with all stations. This processor:

1. Parses the NASA LaRC mirror directory listing to find monthly-mean TXT files
2. Downloads each compound file
3. Parses the AGAGE monthly-mean format (station columns, monthly rows)
4. Outputs a tidy long-format parquet with compound, station, date, value

AGAGE monthly-mean TXT format (typical):
    Header lines with station names and compound info
    Decimal year, station1_value, station2_value, ...

NOTE: This processor depends on the NASA LaRC mirror page structure. If the
mirror layout changes, the URL patterns will need updating. The primary
gatech.edu site provides a more structured download but is frequently offline.

Wishlist ID: D005
Study: STUDY_02_ATMOSPHERIC_GHG (halocarbon section)
"""

from __future__ import annotations
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from utils.download import http_get_bytes
from utils.provenance import attach_provenance_columns, stamp_processed


SOURCE_ID = "AGAGE"
SERIES_ID = "agage_halocarbons_monthly"

AGAGE_BASE = "https://www-air.larc.nasa.gov/missions/agage/data"
MONTHLY_PATTERN = re.compile(r'href="([^"]*monthly[^"]*\.txt)"', re.IGNORECASE)
# Also match files ending in _mm.txt or _mon.txt
ALT_PATTERN = re.compile(r'href="([^"]*(?:_mm|_mon|_monthly)[^"]*\.txt)"', re.IGNORECASE)


def _find_latest_raw() -> Path:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "agage"
    candidates = sorted(raw_dir.glob("agage_index_*.html"))
    if not candidates:
        raise FileNotFoundError(f"No AGAGE index file in {raw_dir}; run L51 first.")
    return candidates[-1]


def _parse_agage_monthly_txt(path: Path) -> pd.DataFrame:
    """Parse an individual AGAGE monthly-mean TXT file.

    Typical format:
      # Header lines ...
      # Station: Cape Grim   Compound: CFC-12
      DecYear   value1   value2   ...
      1978.042  298.5   301.2   ...

    Returns long-format DataFrame with columns: date, station, compound, value
    """
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()

    # Extract compound name from header comments
    compound = "unknown"
    stations: list[str] = []
    header_done = False
    data_start = 0

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#") or stripped.startswith("!"):
            # Try to extract compound from comment
            cm = re.search(r'(?:Compound|Species|Gas)[:\s]+([A-Za-z0-9_-]+)', stripped, re.IGNORECASE)
            if cm:
                compound = cm.group(1)
            # Try to extract station names
            sm = re.findall(r'(?:Station|Site)[:\s]+([A-Za-z0-9_./ -]+)', stripped, re.IGNORECASE)
            stations.extend(sm)
            continue
        if not stripped:
            continue
        # First non-comment line with numeric data
        tokens = stripped.split()
        if tokens and not header_done:
            try:
                float(tokens[0])
                # Check if this is a column header or data
                if len(tokens) > 1:
                    try:
                        float(tokens[1])
                        # This is a data line
                        data_start = i
                        header_done = True
                    except ValueError:
                        # Column header line -- extract station names
                        stations = tokens[1:]
                        continue
            except ValueError:
                continue
        if header_done:
            break

    if not header_done:
        # Fallback: search for first all-numeric line
        for i, line in enumerate(lines):
            tokens = line.strip().split()
            if len(tokens) >= 2:
                try:
                    float(tokens[0])
                    float(tokens[1])
                    data_start = i
                    break
                except ValueError:
                    continue

    if data_start == 0:
        return pd.DataFrame()

    # Parse data lines
    rows: list[dict] = []
    for line in lines[data_start:]:
        tokens = line.strip().split()
        if len(tokens) < 2:
            continue
        try:
            dec_year = float(tokens[0])
        except ValueError:
            continue

        yr = int(dec_year)
        frac = dec_year - yr
        mo = int(np.floor(frac * 12)) + 1
        mo = max(1, min(12, mo))
        date = pd.Timestamp(year=yr, month=mo, day=1, tz="utc")

        for si in range(1, len(tokens)):
            try:
                val = float(tokens[si])
            except ValueError:
                continue
            if val <= -999:
                continue
            station_name = stations[si - 1] if si - 1 < len(stations) else f"station_{si}"
            rows.append({
                "date": date,
                "station": station_name.strip(),
                "compound": compound,
                "value": val,
            })

    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def main() -> Path:
    # Load the index page and discover monthly files
    index_path = _find_latest_raw()
    print(f"[P51] reading index: {index_path.name}")

    # Try to fetch the actual monthly data files from the NASA LaRC mirror
    # First download the index page fresh to get current file listing
    try:
        html = http_get_bytes(AGAGE_BASE).decode("utf-8", errors="replace")
    except Exception as exc:
        print(f"[P51] WARNING: cannot re-fetch mirror index: {exc}")
        print("[P51] attempting to use cached index...")
        html = index_path.read_text(encoding="utf-8", errors="replace")

    # Find monthly mean file links
    monthly_files = MONTHLY_PATTERN.findall(html)
    if not monthly_files:
        monthly_files = ALT_PATTERN.findall(html)

    if not monthly_files:
        print("[P51] WARNING: no monthly-mean TXT files found in AGAGE index.")
        print("[P51] The NASA LaRC mirror may use a different directory structure.")
        print("[P51] Creating empty output. Navigate to the mirror to find actual file URLs.")
        df = pd.DataFrame(columns=["date", "station", "compound", "value"])
    else:
        print(f"[P51] found {len(monthly_files)} monthly-mean file(s)")

        all_dfs: list[pd.DataFrame] = []
        out_dir = Path(__file__).resolve().parent.parent / "data" / "raw" / "agage"
        for fn in monthly_files[:5]:  # Cap at 5 files to be safe
            file_url = f"{AGAGE_BASE}/{fn}" if not fn.startswith("http") else fn
            try:
                raw = http_get_bytes(file_url, timeout=120)
                local = out_dir / fn.split("/")[-1]
                local.write_bytes(raw)
                df_part = _parse_agage_monthly_txt(local)
                if not df_part.empty:
                    all_dfs.append(df_part)
                    print(f"[P51]   parsed {fn}: {len(df_part)} rows")
            except Exception as exc:
                print(f"[P51]   WARNING: could not download/parse {fn}: {exc}")

        if all_dfs:
            df = pd.concat(all_dfs, ignore_index=True)
        else:
            print("[P51] WARNING: no data parsed from any AGAGE file.")
            df = pd.DataFrame(columns=["date", "station", "compound", "value"])

    df = df.sort_values(["compound", "station", "date"]).reset_index(drop=True)
    print(f"[P51] total: {len(df):,} rows "
          f"(compounds: {df['compound'].nunique()}, stations: {df['station'].nunique()})")

    df = attach_provenance_columns(df, source_ids=[SOURCE_ID])

    out_dir = Path(__file__).resolve().parent.parent / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{SERIES_ID}.parquet"
    df.to_parquet(out_path, index=False)
    print(f"[P51] wrote {out_path}  ({len(df):,} rows)")

    stamp_processed(
        series_id=SERIES_ID,
        source_ids=[SOURCE_ID],
        in_paths=[index_path],
        out_path=out_path,
        n_rows=len(df),
        notes=(
            "AGAGE monthly mean halocarbons from NASA LaRC mirror. "
            "Parsed from individual compound TXT files. "
            "Stations: 12+ global sites. Compounds: CFCs, HCFCs, HFCs, SF6, etc. "
            "Units: mole fraction (ppt or ppb depending on compound)."
        ),
    )
    return out_path


if __name__ == "__main__":
    main()