# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
Time conventions and baseline helpers.

Standard baselines:
    1850-1900  IPCC pre-industrial (warming-since-PI calculations)
    1981-2010  Common modern (most native records)
    1991-2020  Current WMO normal period
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable

import pandas as pd


@dataclass(frozen=True)
class Baseline:
    name: str
    start: int  # inclusive year
    end: int    # inclusive year

    def __repr__(self) -> str:
        return f"<Baseline {self.name} {self.start}-{self.end}>"


IPCC_PI = Baseline("ipcc_pre_industrial", 1850, 1900)
COMMON_MODERN = Baseline("common_modern", 1981, 2010)
WMO_NORMAL = Baseline("wmo_normal", 1991, 2020)

BASELINES = {b.name: b for b in (IPCC_PI, COMMON_MODERN, WMO_NORMAL)}


def to_monthly_period_index(df: pd.DataFrame, date_col: str = "date") -> pd.DataFrame:
    """Convert a date column to a monthly PeriodIndex (UTC-naive month resolution)."""
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col], utc=True)
    df[date_col] = df[date_col].dt.to_period("M").dt.to_timestamp()
    return df


def rebaseline_anomaly(
    series: pd.Series,
    dates: pd.Series,
    target: Baseline,
    source_baseline: Baseline | None = None,
) -> pd.Series:
    """
    Re-baseline an anomaly series to `target` baseline.
    If `source_baseline` is given: shift = mean(target_window) - 0 (assumes source-zero-mean over source_baseline).
    Otherwise: assume series is in absolute units and we compute true anomaly vs target window mean.

    Returns new Series, same index.
    """
    dates = pd.to_datetime(dates, utc=True)
    years = dates.dt.year
    in_target = (years >= target.start) & (years <= target.end)
    if not in_target.any():
        raise ValueError(
            f"No data within target baseline {target.start}-{target.end} "
            f"(data range: {years.min()}-{years.max()})"
        )
    target_mean = series[in_target].mean()

    if source_baseline is None:
        # Treat series as absolute -> compute anomaly directly
        return series - target_mean

    # Treat series as anomaly vs source_baseline -> shift to target
    in_source = (years >= source_baseline.start) & (years <= source_baseline.end)
    if not in_source.any():
        raise ValueError(
            f"No data within source baseline {source_baseline.start}-{source_baseline.end}"
        )
    # series was anomaly vs source_baseline; we want anomaly vs target_baseline
    # shift = mean over target window (in source-anomaly units)
    shift = series[in_target].mean()
    return series - shift


def annual_mean(df: pd.DataFrame, date_col: str = "date", value_cols: Iterable[str] | None = None) -> pd.DataFrame:
    """Aggregate a monthly/daily dataframe to annual means."""
    df = df.copy()
    df[date_col] = pd.to_datetime(df[date_col], utc=True)
    df["year"] = df[date_col].dt.year
    if value_cols is None:
        value_cols = [c for c in df.columns if c not in (date_col, "year") and pd.api.types.is_numeric_dtype(df[c])]
    agg = df.groupby("year")[list(value_cols)].mean().reset_index()
    return agg
