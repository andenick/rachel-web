# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
Geographic conventions: ISO3 country codes, region groupings, lat/lon helpers.

Crosswalk lives at data/lookup/iso3_crosswalk.csv (built by code/build_lookup.py).
Region groupings at data/lookup/region_groupings.csv.
"""

from __future__ import annotations
from functools import lru_cache
from pathlib import Path

import pandas as pd


_LOOKUP_DIR = Path(__file__).resolve().parents[2] / "data" / "lookup"


@lru_cache(maxsize=1)
def iso3_crosswalk() -> pd.DataFrame:
    """Return ISO3 crosswalk dataframe. Columns: iso3, iso2, name, m49, region_wb, income_wb."""
    p = _LOOKUP_DIR / "iso3_crosswalk.csv"
    if not p.exists():
        raise FileNotFoundError(
            f"{p} not built. Run code/build_lookup.py first."
        )
    return pd.read_csv(p)


@lru_cache(maxsize=1)
def region_groupings() -> pd.DataFrame:
    """Country -> region(s) mapping. Columns: iso3, region_wb, region_un, region_ipcc_ar6, income_wb."""
    p = _LOOKUP_DIR / "region_groupings.csv"
    if not p.exists():
        raise FileNotFoundError(
            f"{p} not built. Run code/build_lookup.py first."
        )
    return pd.read_csv(p)


def to_iso3(value: str) -> str | None:
    """Best-effort conversion of a country name / ISO2 / ISO3 to canonical ISO3.
    Returns None if not resolvable.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    v = value.strip()
    if len(v) == 3 and v.isalpha() and v.isupper():
        return v
    cw = iso3_crosswalk()
    # Try ISO2 first
    if len(v) == 2:
        m = cw.loc[cw["iso2"].str.upper() == v.upper(), "iso3"]
        if not m.empty:
            return m.iloc[0]
    # Try name (case-insensitive)
    m = cw.loc[cw["name"].str.lower() == v.lower(), "iso3"]
    if not m.empty:
        return m.iloc[0]
    # Try contains (riskier)
    m = cw.loc[cw["name"].str.lower().str.contains(v.lower(), na=False), "iso3"]
    if len(m) == 1:
        return m.iloc[0]
    return None


def validate_lat_lon(lat: float, lon: float) -> None:
    if not (-90.0 <= lat <= 90.0):
        raise ValueError(f"Latitude {lat} outside [-90, 90]")
    if not (-180.0 <= lon <= 180.0):
        raise ValueError(f"Longitude {lon} outside [-180, 180]")


def normalize_longitude(lon: float, convention: str = "minus180_180") -> float:
    """Convert between [0, 360] and [-180, 180] longitude conventions."""
    if convention == "minus180_180":
        return ((lon + 180) % 360) - 180
    if convention == "zero_360":
        return lon % 360
    raise ValueError(f"Unknown convention: {convention}")
