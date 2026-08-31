# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
Rachel Climate Data — Phase 10: Comprehensive Quality Assurance Pass

Checks all 14 merged climate panels in data/merged/ and writes a
VALIDATION_REPORT.md to output/.

Checks performed (per-panel, adapted to panel shape):
  1. Schema: required columns present, no entirely-null columns, dtype consistency
  2. Continuity: time-series gap detection (>2x expected cadence)
  3. Range: physically-plausible value bounds or 5-sigma outlier flags
  4. Duplicates: duplicate (date, variable, source) tuples
  5. Freshness: how current is the latest data point
  6. Cross-source consistency: temperature panel multi-source comparison
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from collections import defaultdict

# ── Paths ──────────────────────────────────────────────────────────────────
PROJ = Path(__file__).resolve().parents[1]
MERGED = PROJ / "data" / "merged"
OUTDIR = PROJ / "output"
OUTDIR.mkdir(parents=True, exist_ok=True)

# ── Physical-range definitions ─────────────────────────────────────────────
# (variable_name_or_column_suffix) -> (min_val, max_val, units_description)
RANGE_MAP = {
    # Temperature anomalies (deg C vs baseline)
    "GISTEMP":          (-3, 3, "°C anomaly"),
    "NOAA_GlobalTemp":  (-3, 3, "°C anomaly"),
    "HadCRUT5":         (-3, 3, "°C anomaly"),
    "Berkeley_Earth":   (-3, 3, "°C anomaly"),
    "UAH_TLT":          (-3, 3, "°C anomaly"),
    "RSS_TLT":          (-3, 3, "°C anomaly"),
    "CRUTEM5":          (-3, 3, "°C anomaly"),
    "Cowtan_Way":       (-3, 3, "°C anomaly"),
    # NCEP_R1: reported in raw K or mixed units — let 5-sigma catch outliers
    # GHGs
    "CO2_MLO":          (250, 500, "ppm"),
    "CO2_Global":       (250, 500, "ppm"),
    "CH4":              (1400, 2000, "ppb"),
    "N2O":              (280, 380, "ppb"),
    # Sea level
    "gmsl_cm":          (-50, 50, "cm"),            # ~20 cm rise since 1993, but allow wide
    "gmsl_smoothed_cm": (-50, 50, "cm"),
    # Ocean
    "sst":              (-5, 35, "°C"),
    "ohc_0_700":        (0, 500, "10^22 J"),
    "ohc_0_2000":       (0, 500, "10^22 J"),
    "amoc_26n":         (5, 30, "Sv"),
    # Cryosphere
    "sea_ice_extent":   (0, 20, "10^6 km²"),
    "sea_ice_area":     (0, 16, "10^6 km²"),
    "ice_volume":       (0, 40, "10^3 km³"),
    "permafrost_temp":  (-30, 10, "°C"),
    "glacier_mass":     (-50, 5, "10^3 kg/m²"),
    "ice_sheet_mass":   (-10000, 5000, "Gt"),
    "greenland_smb":    (0, 1000, "Gt/yr"),        # annual SMB typically 200-700 Gt/yr
    "greenland_mass_balance": (-5000, 1000, "Gt/yr"),
    "greenland_discharge":    (0, 1000, "Gt/yr"),
    "greenland_basal_mb":     (-50, 50, "Gt/yr"),
    "snow_cover":       (0, 100, "10^6 km²"),
    # Water
    "precipitation":    (0, 10000, "mm"),
    "drought":          (-5, 5, "SPEI"),
    "runoff":           (0, 5000, "mm/yr"),
    "soil_moisture":    (0, 1, "m³/m³"),
    "evaporation":      (0, 5000, "mm/yr"),
    "river_discharge":  (0, 200000, "m³/s"),
    # Cyclones
    "max_wind_kt":      (0, 200, "kt"),
    "min_pres_mb":      (850, 1050, "mb"),
    "ace":              (0, 100, "10^4 kt²"),
    # Extremes
    "fatalities":       (0, 500000, "count"),
    "fat":              (0, 500000, "count"),
    "severity":         (0, 10, "index"),
    "mag":              (0, 5, "F-scale"),
    "modis_fires":      (0, 500000, "count"),
    "viirs_fires":      (0, 1000000, "count"),
    "total_fires":      (0, 1500000, "count"),
    # Projections
    "tas":              (270, 320, "K"),
    "pr":               (0, 0.01, "kg m-2 s-1"),
    # Socio
    "discuss":          (0, 100, "%"),
    "happening":        (0, 100, "%"),
    "worried":          (0, 100, "%"),
    "human":            (0, 100, "%"),
}

# ── Panel metadata/registry ────────────────────────────────────────────────
PANEL_META = {
    "STUDY_01_temp_panel": {
        "name": "Temperature (STUDY 01)",
        "time_col": "date",
        "cadence": "monthly",
        "value_cols": ["GISTEMP", "NOAA_GlobalTemp", "HadCRUT5", "Berkeley_Earth",
                       "UAH_TLT", "RSS_TLT", "CRUTEM5", "Cowtan_Way", "NCEP_R1"],
        "source_col": None,  # multi-source in columns
        "time_series": True,
        "description": "Global surface temperature anomalies (°C vs baseline) from 9 datasets",
    },
    "STUDY_02_ghg_panel": {
        "name": "GHG Concentrations (STUDY 02)",
        "time_col": "date",
        "cadence": "monthly",
        "value_cols": ["CO2_MLO", "CO2_Global", "CH4", "N2O"],
        "source_col": None,
        "time_series": True,
        "description": "Atmospheric greenhouse gas concentrations",
    },
    "STUDY_03_sea_level_panel": {
        "name": "Sea Level (STUDY 03)",
        "time_col": "date",
        "cadence": "10-daily",
        "value_cols": ["gmsl_cm", "gmsl_smoothed_cm"],
        "source_col": "source",
        "time_series": True,
        "description": "Global mean sea level from satellite altimetry",
    },
    "STUDY_04_ocean_panel": {
        "name": "Ocean (STUDY 04)",
        "time_col": "date",
        "cadence": "monthly",
        "value_cols": ["value"],  # long-format
        "var_col": "variable",
        "source_col": "source",
        "time_series": True,
        "description": "Ocean variables: SST, OHC, AMOC from multiple sources",
    },
    "STUDY_05_cryo_panel": {
        "name": "Cryosphere (STUDY 05)",
        "time_col": "date",
        "cadence": "mixed",        # sea ice = monthly, Greenland mass balance = annual
        "value_cols": ["value"],
        "var_col": "variable",
        "source_col": "source",
        "time_series": True,
        "description": "Cryosphere: sea ice (monthly), ice sheets/permafrost/glaciers (annual)",
    },
    "STUDY_06_water_panel": {
        "name": "Water (STUDY 06)",
        "time_col": "date",
        "cadence": "monthly",
        "value_cols": ["value"],
        "var_col": "variable",
        "source_col": "source",
        "time_series": True,
        "description": "Water cycle: precipitation, drought, runoff, soil moisture",
    },
    "STUDY_07_country_panel": {
        "name": "Country Emissions (STUDY 07)",
        "time_col": "year",
        "cadence": "yearly",
        "value_cols": ["co2_incl_luc_mt", "fossil_co2_mt", "co2_per_capita_t",
                       "primary_energy_twh", "population"],
        "source_col": "source_id",
        "time_series": True,   # per-country time series
        "panel_cols": ["iso3", "country"],
        "description": "Country-level emissions and energy (OWID), 1850-present",
    },
    "STUDY_09_energy_panel": {
        "name": "Energy (STUDY 09)",
        "time_col": "year",
        "cadence": "yearly",
        "value_cols": ["primary_energy_consumption", "electricity_generation",
                       "low_carbon_share_elec", "renewables_share_elec"],
        "source_col": "source_id",
        "time_series": True,
        "panel_cols": ["iso3", "country"],
        "description": "Country-level energy mix (OWID), 1980s-present",
    },
    "STUDY_10_cyclones_panel": {
        "name": "Cyclones (STUDY 10)",
        "time_col": "first_obs",
        "cadence": "event",
        "value_cols": ["max_wind_kt", "min_pres_mb", "ace"],
        "source_col": "source",
        "time_series": False,
        "schema_type_col": "schema_type",
        "description": "Tropical cyclone tracks (IBTrACS) and basin summaries",
    },
    "STUDY_11_extremes_panel": {
        "name": "Extremes (STUDY 11)",
        "time_col": "date",   # varies by schema_type
        "cadence": "event",
        "value_cols": ["fatalities", "fat", "severity", "mag", "total_fires"],
        "source_col": "source",
        "time_series": False,
        "schema_type_col": "schema_type",
        "description": "Extreme events: floods (DFO), tornadoes (SPC), fires (FIRMS)",
    },
    "STUDY_12_projections_panel": {
        "name": "Projections (STUDY 12)",
        "time_col": "year",
        "cadence": "mixed",
        "value_cols": ["value"],
        "var_col": "variable",
        "source_col": "source",
        "time_series": True,
        "description": "Climate projections (CMIP6 downscaled, SSP scenarios)",
    },
    "STUDY_13_policy_panel": {
        "name": "Policy (STUDY 13)",
        "time_col": None,
        "cadence": "mixed",
        "value_cols": [],   # extremely heterogeneous
        "source_col": "source",
        "time_series": False,
        "description": "Policy data: NDCs, NetZero, ETS, IMF subsidies, CAT ratings",
    },
    "STUDY_14_aq_panel": {
        "name": "Air Quality (STUDY 14)",
        "time_col": "latest_record",
        "cadence": "snapshot",
        "value_cols": ["station_count", "sensor_count"],
        "source_col": "source",
        "time_series": False,
        "description": "Air quality station metadata (OpenAQ)",
    },
    "STUDY_16_socio_panel": {
        "name": "Socio/Political (STUDY 16)",
        "time_col": None,
        "cadence": "cross_sectional",
        "value_cols": ["discuss", "happening", "worried", "human", "consensus"],
        "source_col": "source",
        "time_series": False,
        "panel_cols": ["geotype", "geoid", "geoname"],
        "description": "Yale/YPCCC climate opinion survey",
    },
}


# ═══════════════════════════════════════════════════════════════════════════
#  CHECK 1 — Schema
# ═══════════════════════════════════════════════════════════════════════════
def check_schema(df, panel_id):
    """Basic schema integrity checks. Returns list of (severity, message) tuples."""
    issues = []
    meta = PANEL_META.get(panel_id, {})

    # 1a. Required time column
    tc = meta.get("time_col")
    if tc and tc not in df.columns:
        # Try fallback
        for alt in ["date", "year", "first_obs", "latest_record"]:
            if alt in df.columns:
                tc = alt
                break
        else:
            issues.append(("FAIL", f"No time column found; expected '{tc}'"))
            tc = None

    # 1b. Source/provenance column
    sc = meta.get("source_col")
    if sc and sc not in df.columns:
        # Fallback to any column with 'source' in name
        sourcelike = [c for c in df.columns if "source" in c.lower()]
        if sourcelike:
            sc = sourcelike[0]
        else:
            issues.append(("WARN", f"No source column; expected '{sc}'"))

    # 1c. No entirely-null columns
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        issues.append(("WARN", f"Entirely null columns ({len(empty_cols)}): {', '.join(empty_cols[:10])}"))

    # 1d. Dtype consistency — all values in a numeric column should be numeric
    for c in df.columns:
        if df[c].dtype == "object":
            # Check for mixed types within object columns
            non_null = df[c].dropna()
            if len(non_null) > 0:
                types = set(type(v).__name__ for v in non_null.head(500))
                if len(types) > 2:
                    issues.append(("WARN", f"Column '{c}' has mixed types: {types}"))

    # 1e. Expected value columns present
    vcols = meta.get("value_cols", [])
    var_col = meta.get("var_col")
    if var_col and var_col not in df.columns:
        issues.append(("WARN", f"Variable column '{var_col}' missing"))
    elif vcols:
        missing = [vc for vc in vcols if vc not in df.columns]
        if missing:
            issues.append(("WARN", f"Missing expected value columns: {missing}"))

    return issues


# ═══════════════════════════════════════════════════════════════════════════
#  CHECK 2 — Continuity (time-series panels only)
# ═══════════════════════════════════════════════════════════════════════════
def check_continuity(df, panel_id):
    """Check for gaps in time-series data. Returns (issues, gap_info)."""
    meta = PANEL_META.get(panel_id, {})
    issues = []
    gap_info = {"max_gap_days": None, "n_gaps": 0, "max_gap_at": None}

    if not meta.get("time_series"):
        return issues, gap_info

    tc = meta.get("time_col")
    cadence = meta.get("cadence", "monthly")
    if not tc or tc not in df.columns:
        return issues, gap_info

    # Build sorted unique time index
    times = pd.to_datetime(df[tc]).dropna().sort_values().unique()
    if len(times) < 2:
        return issues, gap_info

    # Determine expected cadence and max-allowed gap
    if cadence == "monthly":
        max_gap_days = 93   # 3 months
    elif cadence == "yearly":
        max_gap_days = 1095  # 3 years
    elif cadence == "10-daily":
        max_gap_days = 31
    elif cadence == "weekly":
        max_gap_days = 21
    elif cadence in ("mixed", "event", "snapshot", "cross_sectional"):
        # Non-uniform cadence — continuity checking is meaningless
        return issues, gap_info
    else:
        # Auto-detect median cadence
        diffs = np.diff(times).astype("timedelta64[D]").astype(float)
        if len(diffs) > 0:
            median_gap = np.median(diffs)
            max_gap_days = max(30, median_gap * 3)
        else:
            return issues, gap_info

    diffs = np.diff(times).astype("timedelta64[D]").astype(float)
    gap_mask = diffs > max_gap_days

    if gap_mask.any():
        gap_indices = np.where(gap_mask)[0]
        gap_info["n_gaps"] = len(gap_indices)
        max_gap_idx = gap_indices[np.argmax(diffs[gap_mask])]
        gap_info["max_gap_days"] = int(diffs[max_gap_idx])
        gap_info["max_gap_at"] = f"{str(times[max_gap_idx])[:10]} -> {str(times[max_gap_idx + 1])[:10]}"

        # Report most significant gaps (up to 5)
        sorted_gaps = sorted(
            [(int(diffs[i]), str(times[i])[:10], str(times[i + 1])[:10])
             for i in gap_indices],
            key=lambda x: -x[0]
        )
        severity = "FAIL" if len(gap_indices) > 20 else "WARN"
        top_n = sorted_gaps[:5]
        detail = "; ".join(f"{d}d ({s}→{e})" for d, s, e in top_n)
        issues.append((severity, f"Time gaps > {max_gap_days}d: {len(gap_indices)} gaps. Largest: {detail}"))

    # For panel data (country × year), check per-entity
    panel_cols = meta.get("panel_cols", [])
    if panel_cols and all(c in df.columns for c in panel_cols):
        entity_gaps = []
        for keys, grp in df.groupby(panel_cols):
            yrs = sorted(grp["year"].dropna().unique())
            if len(yrs) < 2:
                continue
            yr_diffs = np.diff(yrs)
            large_gaps = yr_diffs[yr_diffs > 3]
            for g in large_gaps[:3]:
                entity_gaps.append((keys, int(g)))
        if entity_gaps:
            issues.append(("WARN", f"Entity-level year gaps: {len(entity_gaps)} entities. "
                           f"Examples: {entity_gaps[:3]}"))

    return issues, gap_info


# ═══════════════════════════════════════════════════════════════════════════
#  CHECK 3 — Range (physical plausibility)
# ═══════════════════════════════════════════════════════════════════════════
def check_range(df, panel_id):
    """Check values against known physical ranges or 5-sigma bounds."""
    issues = []
    range_flags = []
    meta = PANEL_META.get(panel_id, {})
    max_range_warns = meta.get("max_range_warns", 8)  # cap 5-sigma WARNs per panel

    # Build list of (column, values) to check
    checks = []

    # Long-format panels: check 'value' column per 'variable'
    if "variable" in df.columns and "value" in df.columns:
        for var_name, grp in df.groupby("variable"):
            checks.append((var_name, grp["value"].dropna(), "variable"))
    # Wide-format panels: check each value column
    elif meta.get("value_cols"):
        for vc in meta["value_cols"]:
            if vc in df.columns and df[vc].dtype in ("float64", "float32", "int64", "int32"):
                checks.append((vc, df[vc].dropna(), "column"))
    else:
        # Fallback: check all numeric columns that look like value columns
        for c in df.select_dtypes(include=["number"]).columns:
            if c not in ("year", "month"):
                checks.append((c, df[c].dropna(), "column"))

    for col_name, vals, source_type in checks:
        if len(vals) < 3:
            continue

        # Try explicit range map
        if col_name in RANGE_MAP:
            lo, hi, units = RANGE_MAP[col_name]
            bad = vals[(vals < lo) | (vals > hi)]
            if len(bad) > 0:
                pct = 100 * len(bad) / len(vals)
                pct_str = f"{pct:.1f}%"
                issues.append(("FAIL", f"'{col_name}': {len(bad)}/{len(vals)} ({pct_str}) "
                               f"outside [{lo}, {hi}] {units}. "
                               f"Range: [{bad.min():.3f}, {bad.max():.3f}]"))
                range_flags.append((col_name, "FAIL", len(bad), pct))
            else:
                range_flags.append((col_name, "PASS", 0, 0))
        else:
            # 5-sigma check
            mean, std = vals.mean(), vals.std()
            if std == 0 or np.isnan(std):
                continue
            sigma_lo = mean - 5 * std
            sigma_hi = mean + 5 * std
            bad = vals[(vals < sigma_lo) | (vals > sigma_hi)]
            if len(bad) > 0:
                pct = 100 * len(bad) / len(vals)
                issues.append(("WARN", f"'{col_name}': {len(bad)}/{len(vals)} ({pct:.1f}%) "
                               f"outside 5σ [{sigma_lo:.2f}, {sigma_hi:.2f}]. "
                               f"Range: [{bad.min():.3f}, {bad.max():.3f}]"))
                range_flags.append((col_name, "WARN", len(bad), pct))
            else:
                range_flags.append((col_name, "PASS", 0, 0))

    # Collapse excessive 5-sigma WARNs into a summary (per-panel cap)
    warn_issues = [(sev, msg) for sev, msg in issues if sev == "WARN"]
    fail_issues = [(sev, msg) for sev, msg in issues if sev == "FAIL"]
    if len(warn_issues) > max_range_warns:
        warn_cols = [rf[0] for rf in range_flags if rf[1] == "WARN"]
        total_outliers = sum(rf[2] for rf in range_flags if rf[1] == "WARN")
        collapsed = (f"{len(warn_cols)} variables had 5-sigma outliers ({total_outliers} total "
                     f"rows affected)")
        issues = fail_issues + warn_issues[:max_range_warns] + [("WARN", collapsed)]
        # Remove the collapsed individual WARNs from range_flags (but keep counts)
        for rf in range_flags:
            if rf[1] == "WARN":
                rf = (rf[0], "WARN_collapsed", rf[2], rf[3])

    return issues, range_flags


# ═══════════════════════════════════════════════════════════════════════════
#  CHECK 4 — Duplicates
# ═══════════════════════════════════════════════════════════════════════════
def check_duplicates(df, panel_id):
    """Flag duplicate (time, variable, source) tuples."""
    issues = []
    meta = PANEL_META.get(panel_id, {})

    tc = meta.get("time_col", "date")
    sc = meta.get("source_col", "source")

    # Determine key columns based on panel shape
    key_cols = []
    if tc and tc in df.columns:
        key_cols.append(tc)
    if sc and sc in df.columns:
        key_cols.append(sc)
    if "variable" in df.columns:
        key_cols.append("variable")
    if "hemisphere" in df.columns:
        key_cols.append("hemisphere")

    # For panel data with entity columns
    panel_cols = meta.get("panel_cols", [])
    for pc in panel_cols:
        if pc in df.columns:
            key_cols.append(pc)

    if len(key_cols) >= 2:
        dupes = df.duplicated(subset=key_cols, keep=False)
        n_dupes = dupes.sum()
        if n_dupes > 0:
            n_groups = df[dupes].groupby(key_cols).ngroups
            if n_groups > 0:
                pct = 100 * n_groups / len(df)
                issues.append(("WARN", f"{n_groups} duplicate ({', '.join(key_cols)}) groups "
                               f"({pct:.1f}% of rows affected)"))
    # Also check exact full-row duplicates
    n_full_dupes = df.duplicated().sum()
    if n_full_dupes > 0:
        issues.append(("FAIL", f"{n_full_dupes} exact full-row duplicates"))

    return issues


# ═══════════════════════════════════════════════════════════════════════════
#  CHECK 5 — Freshness
# ═══════════════════════════════════════════════════════════════════════════
def check_freshness(df, panel_id):
    """Check how current the data is."""
    issues = []
    meta = PANEL_META.get(panel_id, {})

    tc = meta.get("time_col")
    cadence = meta.get("cadence", "monthly")

    # Find latest date/time value
    latest_naive = None
    latest_col = None
    latest_str = None
    for c in ["date", "latest_record", "last_obs", "first_obs"]:
        if c in df.columns:
            vals = pd.to_datetime(df[c], errors="coerce").dropna()
            if len(vals) > 0:
                candidate = vals.max()
                c_naive = candidate.tz_localize(None) if candidate.tz else candidate
                if latest_naive is None or c_naive > latest_naive:
                    latest_naive = c_naive
                    latest_col = c
                    latest_str = str(c_naive)[:10]

    # Handle year columns — may be int, float, or datetime-encoded
    # Also fix: if latest_naive is clearly a year-encoded timestamp (<1975), extract actual year
    if latest_naive is not None and latest_naive.year < 1975 and "year" in df.columns:
        # Probable year-encoded datetime (e.g., 2024 ns since epoch = 1970-01-01)
        yr_vals = df["year"].dropna()
        if len(yr_vals) > 0:
            # Try: if datetime64 with small ints that look like years, extract via int64
            if pd.api.types.is_datetime64_any_dtype(yr_vals):
                yr_as_int = yr_vals.astype("int64")
                # Check if these look like years (range 1800-2500)
                if yr_as_int.between(1700, 2500).all():
                    yr_max = int(yr_as_int.max())
                else:
                    yr_max = int(yr_vals.dt.year.max())
            elif pd.api.types.is_numeric_dtype(yr_vals):
                yr_max = int(yr_vals.max())
            else:
                yr_max = int(pd.to_datetime(yr_vals).dt.year.max())
            if yr_max > latest_naive.year:
                latest_naive = pd.Timestamp(year=yr_max, month=12, day=31)
                latest_str = f"{yr_max}-12-31 (year only)"
                latest_col = "year"
    elif latest_naive is None and "year" in df.columns:
        yr_vals = df["year"].dropna()
        if len(yr_vals) > 0:
            # Try: if datetime64 with small ints that look like years, extract via int64
            if pd.api.types.is_datetime64_any_dtype(yr_vals):
                yr_as_int = yr_vals.astype("int64")
                if yr_as_int.between(1700, 2500).all():
                    yr_max = int(yr_as_int.max())
                else:
                    yr_max = int(yr_vals.dt.year.max())
            elif pd.api.types.is_numeric_dtype(yr_vals):
                yr_max = int(yr_vals.max())
            else:
                yr_max = int(pd.to_datetime(yr_vals).dt.year.max())
            latest_col = "year"
            latest_naive = pd.Timestamp(year=yr_max, month=12, day=31)
            latest_str = f"{yr_max}-12-31 (year only)"

    if latest_naive is None:
        issues.append(("WARN", "Cannot determine latest data point"))
        return issues, {}

    now = pd.Timestamp.now()
    days_ago = (now - latest_naive).days
    freshness_info = {"latest": latest_str, "days_ago": days_ago, "col": latest_col}

    if cadence == "monthly" and days_ago > 90:
        issues.append(("WARN", f"Latest data {days_ago} days old (expected ≤90 days for monthly)"))
    elif cadence == "yearly" and days_ago > 400:
        issues.append(("WARN", f"Latest data {days_ago} days old (expected ≤400 days for yearly)"))
    elif cadence == "10-daily" and days_ago > 30:
        issues.append(("WARN", f"Latest data {days_ago} days old (expected ≤30 days for 10-daily)"))
    elif cadence == "event" and days_ago > 365:
        issues.append(("WARN", f"Latest data {days_ago} days old (event-level source)"))

    return issues, freshness_info


# ═══════════════════════════════════════════════════════════════════════════
#  CHECK 6 — Cross-source consistency (temperature panel only)
# ═══════════════════════════════════════════════════════════════════════════
def check_cross_source_temp(df):
    """Compare temperature series: GISTEMP, HadCRUT5, CRUTEM5, Berkeley Earth, NOAA GlobalTemp."""
    issues = []
    compare_cols = ["GISTEMP", "HadCRUT5", "Berkeley_Earth", "NOAA_GlobalTemp", "CRUTEM5"]

    available = [c for c in compare_cols if c in df.columns and df[c].notna().sum() > 10]
    if len(available) < 2:
        return issues, []

    # Compute annual means to reduce noise
    if "year" not in df.columns and "date" in df.columns:
        df = df.copy()
        df["year"] = df["date"].dt.year

    ann = df.groupby("year")[available].mean()
    divergence_flags = []

    # Pairwise comparison: compute max difference across all pairs per year
    for year_idx in ann.index:
        year_vals = ann.loc[year_idx].dropna()
        if len(year_vals) < 2:
            continue
        max_diff = year_vals.max() - year_vals.min()
        if max_diff > 0.3:
            # Find which pair
            pairs = []
            for i, vi in zip(year_vals.index, year_vals):
                for j, vj in zip(year_vals.index, year_vals):
                    if i < j and abs(vi - vj) > 0.3:
                        pairs.append(f"{i}({vi:.2f}) vs {j}({vj:.2f})")
            divergence_flags.append({"year": int(year_idx), "max_diff": round(max_diff, 3),
                                     "pairs": pairs[:3]})

    if divergence_flags:
        n_flags = len(divergence_flags)
        n_years = len(ann)
        # Show the worst
        worst = max(divergence_flags, key=lambda x: x["max_diff"])
        issues.append(("WARN", f"Cross-source divergence: {n_flags}/{n_years} years exceed 0.3°C. "
                       f"Worst: {worst['year']} (max diff {worst['max_diff']:.3f}°C)"

                       f" between {worst['pairs'][0]}"))

    return issues, divergence_flags


# ═══════════════════════════════════════════════════════════════════════════
#  Main QA runner
# ═══════════════════════════════════════════════════════════════════════════
def run_qa():
    """Run all checks on all panels."""
    panels = sorted(MERGED.glob("STUDY_*.parquet"))
    if not panels:
        print("ERROR: No parquet panels found in data/merged/")
        return

    results = {}
    total_passes = 0
    total_warns = 0
    total_fails = 0
    total_n_issues = 0

    print(f"\n{'='*70}")
    print(f"  RACHEL CLIMATE DATA — PHASE 10 QA PASS")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  14 panels in data/merged/")
    print(f"{'='*70}\n")

    for panel_path in panels:
        panel_id = panel_path.stem
        meta = PANEL_META.get(panel_id, {})
        panel_name = meta.get("name", panel_id)

        print(f"  QA: {panel_name}...")

        try:
            df = pd.read_parquet(panel_path)
        except Exception as e:
            results[panel_id] = {
                "status": "READ_ERROR",
                "error": str(e)[:200],
                "rows": 0,
                "issues": [],
            }
            total_fails += 1
            print(f"     ERROR: {str(e)[:120]}")
            continue

        n_rows = len(df)
        panel_issues = []

        # ── Check 1: Schema ──
        schema_issues = check_schema(df, panel_id)
        panel_issues.extend(schema_issues)

        # ── Check 2: Continuity ──
        cont_issues, gap_info = check_continuity(df, panel_id)
        panel_issues.extend(cont_issues)

        # ── Check 3: Range ──
        range_issues, range_flags = check_range(df, panel_id)
        panel_issues.extend(range_issues)

        # ── Check 4: Duplicates ──
        dup_issues = check_duplicates(df, panel_id)
        panel_issues.extend(dup_issues)

        # ── Check 5: Freshness ──
        fresh_issues, fresh_info = check_freshness(df, panel_id)
        panel_issues.extend(fresh_issues)

        # ── Check 6: Cross-source (temp only) ──
        cross_flags = []
        if panel_id == "STUDY_01_temp_panel":
            cross_issues, cross_flags = check_cross_source_temp(df)
            panel_issues.extend(cross_issues)

        # ── Tally ──
        n_passes = 0
        n_warns = 0
        n_fails = 0
        for sev, msg in panel_issues:
            if sev == "FAIL":
                n_fails += 1
            else:
                n_warns += 1

        total_passes += 1 if n_fails == 0 and n_warns == 0 else 0
        total_warns += n_warns
        total_fails += n_fails
        total_n_issues += len(panel_issues)

        results[panel_id] = {
            "rows": n_rows,
            "cols": len(df.columns),
            "name": panel_name,
            "issues": panel_issues,
            "n_passes": n_passes,
            "n_warns": n_warns,
            "n_fails": n_fails,
            "gap_info": gap_info,
            "range_flags": range_flags,
            "freshness": fresh_info if 'fresh_info' in dir() else {},
            "cross_flags": cross_flags,
        }

        status_bar = ""
        if n_fails > 0:
            status_bar += " FAIL"
        if n_warns > 0:
            status_bar += " WARN"
        if n_fails == 0 and n_warns == 0:
            status_bar = " OK"
        print(f"     [{n_rows:,} rows]{status_bar}")

    # ── Write report ──
    write_report(results, total_warns, total_fails, total_n_issues)
    return results


# ═══════════════════════════════════════════════════════════════════════════
#  Report writer
# ═══════════════════════════════════════════════════════════════════════════
def write_report(results, total_warns, total_fails, total_issues):
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    report_path = OUTDIR / "VALIDATION_REPORT.md"

    # ── Health score ──
    n_panels = len(results)
    if n_panels == 0:
        score = 0
    else:
        # Score per panel: starts at 100, -10 per FAIL, -3 per WARN, cap at 0
        panel_scores = []
        for pid, r in results.items():
            pscore = max(0, 100 - 10 * r.get("n_fails", 0) - 3 * r.get("n_warns", 0))
            panel_scores.append(pscore)
        score = round(sum(panel_scores) / len(panel_scores), 1)

    # ── Build markdown ──
    lines = []
    lines.append(f"# Rachel Climate Data — Phase 10: Validation Report\n")
    lines.append(f"**Generated:** {now_str}  ")
    lines.append(f"**Panels checked:** {n_panels}  ")
    lines.append(f"**Total rows:** {sum(r['rows'] for r in results.values()):,}  ")
    lines.append(f"**Total issues:** {total_issues} ({total_fails} FAIL, {total_warns} WARN)  \n")
    lines.append(f"## Overall Health Score: **{score}%**\n")
    lines.append(f"> Scoring: 100 base per panel, −10 per FAIL, −3 per WARN.\n")

    # ── Summary table ──
    lines.append("## Summary Table\n")
    lines.append("| Panel | Rows | Status | PASS | WARN | FAIL |")
    lines.append("|-------|------|--------|------|------|------|")
    for panel_id in sorted(results.keys(), key=lambda x: x if x else ""):
        r = results[panel_id]
        name = r.get("name", panel_id)
        rows = r.get("rows", 0)
        nw = r.get("n_warns", 0)
        nf = r.get("n_fails", 0)
        np_ok = r.get("n_passes", 0)
        status = "✅" if nf == 0 and nw == 0 else ("⚠️" if nf == 0 else "❌")
        lines.append(f"| {name} | {rows:,} | {status} | {np_ok} | {nw} | {nf} |")

    lines.append("")

    # ── Per-panel detail ──
    lines.append("## Per-Panel Detail\n")
    for panel_id in sorted(results.keys()):
        r = results[panel_id]
        name = r.get("name", panel_id)
        rows = r.get("rows", 0)
        cols = r.get("cols", 0)
        nw = r.get("n_warns", 0)
        nf = r.get("n_fails", 0)
        issues = r.get("issues", [])

        lines.append(f"### {name}\n")
        lines.append(f"- **Rows:** {rows:,} | **Columns:** {cols}")
        lines.append(f"- **Status:** {nf} FAIL, {nw} WARN\n")

        # Freshness
        fi = r.get("freshness", {})
        if fi:
            latest = fi.get("latest", "?")
            days = fi.get("days_ago", "?")
            col = fi.get("col", "?")
            lines.append(f"- **Freshness:** latest = {latest} ({days} days ago, col: {col})")

        # Continuity
        gi = r.get("gap_info", {})
        if gi.get("n_gaps", 0) > 0:
            lines.append(f"- **Continuity:** {gi['n_gaps']} gaps detected; "
                         f"max gap = {gi['max_gap_days']} days at {gi['max_gap_at']}")

        # Range flags
        rf = r.get("range_flags", [])
        if rf:
            bad_rf = [(name, sev, n, pct) for name, sev, n, pct in rf if sev != "PASS"]
            if bad_rf:
                lines.append(f"- **Range flags:** {len(bad_rf)} variables had out-of-range values")

        # Issue list
        if issues:
            lines.append("\n**Issues:**\n")
            for sev, msg in issues:
                emoji = "🔴" if sev == "FAIL" else "🟡"
                lines.append(f"- {emoji} **{sev}:** {msg}")
        else:
            lines.append("\n*No issues detected.*")

        lines.append("")

    # ── Cross-source temperature detail ──
    if "STUDY_01_temp_panel" in results:
        cf = results["STUDY_01_temp_panel"].get("cross_flags", [])
        if cf:
            lines.append("## Cross-Source Temperature Divergence\n")
            lines.append("Years where global temperature datasets diverge > 0.3°C:\n")
            lines.append("| Year | Max Diff (°C) | Most Divergent Pair |")
            lines.append("|------|---------------|---------------------|")
            for flag in sorted(cf[:20], key=lambda x: -x["max_diff"]):
                lines.append(f"| {flag['year']} | {flag['max_diff']:.3f} | {flag['pairs'][0]} |")
            lines.append("")

    # ── Methodology note ──
    lines.append("## Methodology\n")
    lines.append("1. **Schema:** verifies time/provenance/value columns, flags entirely-null columns and mixed dtype columns  ")
    lines.append("2. **Continuity:** detects gaps > 2× expected cadence (93d monthly, 1095d yearly, 31d 10-daily)  ")
    lines.append("3. **Range:** checks against known physical bounds (temperature anomaly, CO₂, CH₄, sea level, etc.)  ")
    lines.append("   or flags 5-sigma outliers for unmapped variables  ")
    lines.append("4. **Duplicates:** flags duplicate (date, variable, source) tuples and exact full-row duplicates  ")
    lines.append("5. **Freshness:** compares latest data point against expected update cadence  ")
    lines.append("6. **Cross-source:** for temperature, flags annual means where datasets diverge > 0.3°C  \n")

    lines.append(f"*Script: `code/V10_qa_all.py` — run from `Technical/AnuData/`*  \n")

    text = "\n".join(lines)
    report_path.write_text(text, encoding="utf-8")

    print(f"\n{'='*70}")
    print(f"  Report written: {report_path}")
    print(f"  Health score: {score}%")
    print(f"  Total: {total_fails} FAIL, {total_warns} WARN across {n_panels} panels")
    print(f"{'='*70}")


if __name__ == "__main__":
    run_qa()