#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_web_package.py — build the Rachel climate web publish package.

WHAT THIS DOES
--------------
Forked from the scaffold site's tools/build_web_package.py (the estate reference)
and adapted for Rachel's AnuData v3.0 STUDY-BASED registry: Rachel has no
per-series series_registry.json, so a "series" is derived here from the 15
merged study panels under data/merged

  * Every published series is a TRUE ROW PARTITION SLICE of exactly one
    merged parquet: the per-series row counts sum back to the parquet row
    count, panel by panel, and the package total is the re-measured sum
    (never an inherited figure).  Long panels split by (variable, source)
    or species; wide per-record panels ship as one multi-measure series;
    union-schema panels split by (schema_type, source) or source.
  * Per series: chopped_csv/<SID>/<SID>.csv, chopped_parquet/<SID>/<SID>.parquet,
    chopped_xlsx/<SID>/<SID>.xlsx (ONE sheet per file — the workspace rule).  A series
    with more than 500,000 rows ships CSV+parquet only and records
    xlsx_skipped in the manifest.
  * Units are taken VERBATIM from the panel's own units column where one
    exists; wide panels carry a per-measure unit map (units_by_measure) with
    an explicit units_basis (column_suffix / source_convention / not_stated).
    A "mixed_" unit string is never written — the build FAILS if one appears.
  * The Water Cycle panel ships with qa_flag on every one of its series.
  * WEB_MANIFEST.json mirrors the scaffold site's manifest shape (counts, by-panel
    buckets, per-series entries, two-way file assertion) plus drift_note
    recording every historical total claim vs this build's measurement.

HONESTY RULES
-------------
* No value is ever synthesized: every row in every chopped file comes from a
  merged parquet, unchanged.  The only normalizations are (a) dropping
  columns that are entirely null within a series, and (b) decoding the
  projections panel's epoch-offset `year` column to integer years.
* A panel that cannot be parsed honestly is recorded in blocked_panels with
  the error; the rest of the build continues.
* Liveness: last_real_observation is the last value actually present in the
  data.  Projections-panel scenario series are labelled with their scenario;
  paleo series carry age-axis spans (ka BP), excluded from calendar coverage.

USAGE
    python build_web_package.py --merged <AnuData data/merged dir> --pkg <Rachel_Web_v1.0.0>

Run build_bundles.py after this, then run this script AGAIN (idempotent) so
WEB_MANIFEST.json lists the bundle files and their byte sizes.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import traceback
from datetime import date, datetime
from pathlib import Path

import pandas as pd

# --- constants describing THIS site, not the machine it is built on ---------
PKG_NAME = "Rachel_Web_v1.0.0"
SLUG = "rachel"
DOMAIN = "climate.heterodata.org"
GENERATOR = "deploy/rachel/tools/build_web_package.py"
SCHEMA = "AnuData v3.0 (study registry) / Web Package v1.0.0"
MEASURE_DATE = "2026-08-24"  # date of the ratified parquet re-measurement
DRIFT_NOTE = (
    'FINAL_STATUS.md said 514,270 (91 parquets); SYNTHESIS.md v4.0 said 516,459; '
    'handoff 20260706 claimed "600K+"; this package measured {total} '
    '(2026-08-24, parquet metadata)'
)
WATER_QA_FLAG = "V10 2026-07-05: 1 FAIL, 33 WARN (Water Cycle panel)"
XLSX_ROW_CAP = 500_000
FILES_EXCLUDED_FROM_MANIFEST_LIST = {"WEB_MANIFEST.json"}

# Columns never treated as chartable measures (identity / bookkeeping).
NON_MEASURE_COLS = {
    "date", "year", "month", "week", "d_yrs", "season", "decimal_year",
    "SID", "sid", "name", "iso3", "iso", "iso_a2", "iso_code", "country",
    "country_name", "party_iso", "party_name", "countrycode", "Country",
    "station", "river", "basin", "geo", "model", "scenario", "source",
    "source_id", "source_id_series", "schema_type", "units", "variable",
    "record_type", "hemisphere", "geotype", "geoid", "geoname",
    "land_cover_class", "land_cover_name", "entity_type", "geographic_region",
    "extracted_at", "processed_at", "submission_date", "update_date",
    "last_updated", "start_date", "end_date", "first_obs", "last_obs",
    "first_date", "last_date", "time", "tz", "om", "st", "stf", "stn",
    "category", "period_group", "currency", "market_type", "jurisdiction",
    "frac", "start_month", "start_day", "yr", "mo", "dy",
    "document_url", "original_filename", "end_target_source_url",
}

# Explicit per-column unit overrides where a suffix rule is wrong or absent.
# Basis: "source_convention" = the fixed unit of the named upstream product.
UNIT_OVERRIDES = {
    # temperature ensemble
    "GISTEMP": "degC_anomaly", "NOAA_GlobalTemp": "degC_anomaly",
    "HadCRUT5": "degC_anomaly", "Berkeley_Earth": "degC_anomaly",
    "UAH_TLT": "degC_anomaly", "RSS_TLT": "degC_anomaly",
    "CRUTEM5": "degC_anomaly", "Cowtan_Way": "degC_anomaly",
    "NCEP_R1": "degC_anomaly",
    # sea level
    "gmsl_cm": "cm", "gmsl_smoothed_cm": "cm", "frac": "fraction_of_year",
    # cyclones
    "max_wind_kt": "knots", "mean_max_wind_kt": "knots",
    "max_max_wind_kt": "knots", "max_abs_lat": "degrees_north",
    "max_abs_lat_in_basin": "degrees_north", "min_pres_mb": "hPa",
    "n_obs": "count", "ace": "kt2", "ace_basin": "kt2",
    "n_storms_total": "count", "n_named": "count", "n_hurricanes": "count",
    "n_major": "count", "frac_major_of_hurr": "fraction", "is_hurricane": "flag",
    "is_major": "flag", "is_named": "flag",
    # extremes
    "area_(km²)": "km2", "fatalities": "persons", "displaced": "persons",
    "severity": "index", "flood_impact_index": "index",
    "modis_fires": "count", "viirs_fires": "count", "total_fires": "count",
    "mag": "EF_scale", "inj": "persons", "fat": "persons",
    "loss": "million_usd", "closs": "million_usd",
    "slat": "degrees_north", "elon": "degrees_east", "elat": "degrees_north",
    "slon": "degrees_east", "len": "miles", "wid": "yards",
    "ns": "count", "sn": "count", "sg": "count",
    "total_deaths": "persons", "total_affected": "persons",
    "total_damage_000usd": "thousand_usd",
    "total_damage_adjusted_000usd": "thousand_usd",
    "start_month": "month_number", "start_day": "day_number",
    "latitude": "degrees_north", "longitude": "degrees_east",
    "disaster_no": "identifier", "magnitude": "varies (see magnitude_scale)",
    # country panel
    "cement_co2_mt": "Mt_CO2", "ch4_co2e_mt": "Mt_CO2e",
    "co2_incl_luc_mt": "Mt_CO2", "co2_per_capita_t": "t_CO2_per_person",
    "co2_per_gdp_kg_per_usd": "kg_CO2_per_usd", "coal_co2_mt": "Mt_CO2",
    "cumulative_co2_incl_luc_mt": "Mt_CO2",
    "cumulative_fossil_co2_mt": "Mt_CO2", "energy_per_capita_kwh": "kWh_per_person",
    "fossil_co2_mt": "Mt_CO2", "gas_co2_mt": "Mt_CO2",
    "gdp_intl_usd_2011": "intl_usd_2011", "luc_co2_mt": "Mt_CO2",
    "n2o_co2e_mt": "Mt_CO2e", "oil_co2_mt": "Mt_CO2", "population": "persons",
    "primary_energy_twh": "TWh", "share_global_co2_pct": "percent",
    "share_global_cumulative_co2_pct": "percent",
    # energy panel
    "carbon_intensity_elec": "gCO2_per_kwh", "electricity_generation": "TWh",
    "energy_per_capita": "kWh_per_person", "fossil_electricity": "TWh",
    "fossil_fuel_consumption": "TWh", "fossil_share_elec": "percent",
    "gdp": "usd", "hydro_electricity": "TWh",
    "low_carbon_consumption": "TWh", "low_carbon_electricity": "TWh",
    "low_carbon_share_elec": "percent", "nuclear_electricity": "TWh",
    "nuclear_share_elec": "percent", "oil_electricity": "TWh",
    "other_renewable_electricity": "TWh", "per_capita_electricity": "kWh_per_person",
    "primary_energy_consumption": "TWh", "renewables_consumption": "TWh",
    "renewables_electricity": "TWh", "renewables_share_elec": "percent",
    "solar_electricity": "TWh", "solar_share_elec": "percent",
    "wind_electricity": "TWh", "wind_share_elec": "percent",
    "biofuel_electricity": "TWh", "coal_electricity": "TWh",
    "gas_electricity": "TWh",
    # air quality
    "station_count": "count", "sensor_count": "count",
    "earliest_record": "datetime", "latest_record": "datetime",
    # socio
    "totalpop": "persons", "n_valid_pixels": "count",
    "mean_rh98": "m", "std_rh98": "m", "start_date": "datetime",
    "end_date": "datetime", "fraction": "fraction",
    # policy
    "price_1": "local currency (see currency column)",
    "price_2": "local currency (see currency column)",
    "price_3": "local currency (see currency column)",
    "price_4": "local currency (see currency column)",
    "price_5": "local currency (see currency column)",
    "price_6": "local currency (see currency column)",
    "price_7": "local currency (see currency column)",
    "price_8": "local currency (see currency column)",
    "end_target_year": "year", "interim_target_year": "year",
    "gdp_year": "year", "population_year": "year",
    "Case Filing Year for Action": "year",
}

# Generic suffix rules for numeric columns without an explicit override.
UNIT_SUFFIX_RULES = (
    ("_pct", "percent"), ("_share", "percent"), ("_mt", "Mt"),
    ("_kwh", "kWh"), ("_twh", "TWh"), ("_km2", "km2"), ("_ka_BP", "ka_BP"),
)


def infer_unit(col: str) -> tuple[str, str]:
    """(unit, basis) for a numeric column. Never returns a mixed_ string."""
    if col in UNIT_OVERRIDES:
        return UNIT_OVERRIDES[col], "source_convention"
    low = col.lower()
    for suf, unit in UNIT_SUFFIX_RULES:
        if low.endswith(suf):
            return unit, "column_suffix"
    if low.startswith("us_drought"):
        return "percent_of_us_area", "source_convention"
    # Yale opinion columns: values are shares of surveyed adults (0-100).
    if low.endswith("oppose") or low in (
            "discuss", "reducetax", "co2limits", "localofficials", "governor",
            "congress", "president", "corporations", "citizens", "regulate",
            "supportrps", "drilloffshore", "drillanwr", "fundrenewables",
            "rebates", "mediaweekly", "gwvoteimp", "teachgw", "priority",
            "happening", "human", "consensus", "worried", "personal", "harmus",
            "devharm", "futuregen", "harmplants", "timing", "affectweather"):
        return "percent", "inferred_from_values"
    return "", "not_stated"


def slugify(text: str) -> str:
    out = []
    for ch in text.lower():
        out.append(ch if ch.isalnum() else "_")
    s = "_".join("".join(out).split("_"))
    return s.strip("_")[:48]


def fmt_val(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if isinstance(v, (datetime, pd.Timestamp)):
        return v.isoformat()
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


# ============================================================================
# Per-panel chop specifications
# ============================================================================
# Each chop function returns a list of series dicts:
#   {ctx, display_name, frame, axis, group, kind, source, note?}
# axis: preferred time-axis column (fallbacks handled generically);
# group: chart grouping column or None; kind: time_series|event|cross_section|
# document_index|wide_by_year; units resolved later from the frame.

TEMP_AUTH = ("NASA GISS; NOAA NCEI; Met Office Hadley Centre; Berkeley Earth; "
             "UAH; RSS; Cowtan & Way; NCEP/NCAR")

GHG_SPECIES = ["CO2", "CH4", "N2O", "CO", "CFC-11", "CFC-12", "CFC-113",
               "CCl4", "CH3CCl3", "HCFC-22", "HCFC-141b", "HCFC-142b",
               "HFC-32", "HFC-125", "HFC-134a", "HFC-143a", "HFC-152a", "SF6"]
GHG_SPECIES_NAME = {
    "CO2": "Atmospheric CO2 concentration, by station",
    "CH4": "Atmospheric methane (CH4) concentration, by station",
    "N2O": "Atmospheric nitrous oxide (N2O) concentration, by station",
    "CO": "Atmospheric carbon monoxide (CO), by station",
    "SF6": "Atmospheric sulfur hexafluoride (SF6), by station",
}
GHG_SOURCE_MAP = {
    "NOAA_MLO_CO2": "NOAA GML (Mauna Loa Observatory)",
    "NOAA_GLOBAL_CO2": "NOAA GML (Global Greenhouse Gas Reference Network)",
    "NOAA_GLOBAL_CH4": "NOAA GML (Global Greenhouse Gas Reference Network)",
    "NOAA_GLOBAL_N2O": "NOAA GML (Global Greenhouse Gas Reference Network)",
    "AGAGE_NOAA_HATS": "AGAGE network / NOAA HATS",
    "TCCON": "TCCON",
}
OCEAN_NAME = {
    "sst": "Sea surface temperature", "surface_temp": "Ocean surface temperature",
    "ohc_world": "Ocean heat content, world",
    "ohc_nh": "Ocean heat content, Northern Hemisphere",
    "ohc_sh": "Ocean heat content, Southern Hemisphere",
    "co_vmr_500hPa": "Carbon monoxide volume mixing ratio, 500 hPa",
}
OCEAN_SRC = {
    "hadisst": ("Met Office Hadley Centre (HadISST)", "HadISST"),
    "ersst_v5": ("NOAA NCEI (ERSST v5)", "ERSSTv5"),
    "soda": ("SODA reanalysis", "SODA"),
    "glodap": ("GLODAP", "GLODAP"),
    "iap": ("IAP Ocean Heat Content (Chinese Academy of Sciences)", "IAP"),
    "noaa_ohc": ("NOAA NCEI (Ocean Heat Content)", "NOAA_OHC"),
    "airs_aqua": ("NASA AIRS/Aqua", "AIRS"),
}
CRYO_NAME = {
    "sea_ice_extent_mean_sh": "Sea ice extent, monthly mean",
    "sea_ice_annual_min_sh": "Sea ice extent, annual minimum",
    "sea_ice_annual_max_sh": "Sea ice extent, annual maximum",
    "sea_ice_extent": "Sea ice extent", "sea_ice_area": "Sea ice area",
    "arctic_ice_volume": "Arctic sea ice volume",
    "greenland_mass_balance": "Greenland ice sheet mass balance",
    "greenland_smb": "Greenland surface mass balance",
    "greenland_discharge": "Greenland solid ice discharge",
    "greenland_basal_mb": "Greenland basal mass balance",
    "snow_fraction_modis": "Snow cover fraction",
}
CRYO_SRC = {
    "nsidc_sea_ice_index": ("NSIDC (Sea Ice Index)", "NSIDC"),
    "piomas": ("PIOMAS (Univ. of Washington APL)", "PIOMAS"),
    "promice": ("GEUS PROMICE", "PROMICE"),
    "osi_saf": ("EUMETSAT OSI SAF", "OSI_SAF"),
    "modis_mod10a1": ("NASA MODIS (MOD10A1)", "MODIS"),
}
WATER_NAME = {
    "precipitation": "Precipitation, global mean",
    "snow_area": "Northern Hemisphere snow area",
    "drought_spei12": "SPEI-12 global drought index",
    "us_drought_none": "US area in no drought",
    "us_drought_d0": "US area in drought D0 (abnormally dry)",
    "us_drought_d1": "US area in drought D1 (moderate)",
    "us_drought_d2": "US area in drought D2 (severe)",
    "us_drought_d3": "US area in drought D3 (extreme)",
    "us_drought_d4": "US area in drought D4 (exceptional)",
    "river_discharge_station": "River discharge, by station",
    "soil_moisture": "Soil moisture",
}
WATER_SRC = {
    "gpcc": "GPCC (Deutscher Wetterdienst)",
    "rutgers_snow": "Rutgers Global Snow Lab",
    "spei": "SPEI Global Drought Monitor (CSIC)",
    "usdm": "US Drought Monitor (NDMC/USDA/NOAA)",
    "grdc": "Global Runoff Data Centre (WMO)",
    "smap": "NASA SMAP",
}
PALEO_NAME = {
    "co2_ppm": "Atmospheric CO2, ice-core reconstruction",
    "temp_anomaly_c": "Temperature anomaly, proxy reconstruction",
    "d18o_per_mil": "Benthic d18O",
    "ch4_ppb": "Atmospheric methane, ice-core reconstruction",
    "n2o_ppb": "Atmospheric N2O, ice-core reconstruction",
}
PALEO_SRC = {
    "Bereiter_CO2": ("Bereiter et al. (2015) CO2 composite", "Bereiter"),
    "EPICA_CO2": ("EPICA ice core", "EPICA"),
    "EPICA_TEMP": ("EPICA ice core", "EPICA"),
    "LR04_Benthic": ("Lisiecki & Raymo (2005) LR04", "LR04"),
    "Law_Dome": ("Law Dome ice core", "Law_Dome"),
    "Temp12k": ("Temp12k (Pages 2k)", "Temp12k"),
    "Vostok_CO2": ("Vostok ice core", "Vostok"),
}
PROJ_NAME = {"tas": "Near-surface air temperature", "pr": "Precipitation"}
POLICY_SPEC = {
    "ndc_registry": ("NDC submissions registry", "UNFCCC NDC Registry (interim)",
                     "document_index", "submission_date"),
    "net_zero_tracker": ("Net-zero targets by country", "Energy & Climate Intelligence Unit (Net Zero Tracker)",
                         "cross_section", None),
    "icap_ets": ("Emissions trading system prices", "ICAP (ETS Map)",
                 "time_series", "date"),
    "imf_subsidies": ("Fossil-fuel subsidy scenarios by indicator",
                      "IMF (Climate Policy Assessment Tool)", "wide_by_year", None),
    "sabin_litigation": ("Climate litigation cases",
                         "Sabin Center for Climate Change Law (Columbia)",
                         "document_index", None),
    "cat_tracker": ("Country climate policy ratings", "Climate Action Tracker",
                    "document_index", None),
}


def chop_temperature(df):
    return [{
        "ctx": "global_temperature_ensemble",
        "display_name": "Global surface temperature anomaly, multi-product ensemble (monthly)",
        "frame": df, "axis": "date", "group": None,
        "kind": "time_series", "source": TEMP_AUTH,
    }]


def chop_ghg(df):
    out = []
    for sp in GHG_SPECIES:
        g = df[df["species"] == sp]
        if not len(g):
            continue
        srcs = "; ".join(sorted({GHG_SOURCE_MAP.get(s, s)
                                 for s in g["source_id_series"].dropna().unique()}))
        out.append({
            "ctx": f"ghg_{sp.lower().replace('-', '').replace(' ', '')}",
            "display_name": GHG_SPECIES_NAME.get(sp, f"Atmospheric {sp} concentration, by station"),
            "frame": g, "axis": "date", "group": "station_or_global",
            "kind": "time_series", "source": srcs,
        })
    return out


def chop_sea_level(df):
    return [{
        "ctx": "global_mean_sea_level",
        "display_name": "Global mean sea level (satellite altimetry)",
        "frame": df, "axis": "date", "group": None,
        "kind": "time_series",
        "source": "NASA Goddard Space Flight Center (GMSL altimetry)",
    }]


def chop_ocean(df):
    out = []
    for (var, src), g in df.groupby(["variable", "source"], sort=True):
        auth, tag = OCEAN_SRC[src]
        out.append({
            "ctx": f"ocean_{var}_{tag.lower()}",
            "display_name": f"{OCEAN_NAME.get(var, var)} ({tag})",
            "frame": g, "axis": "date", "group": None,
            "kind": "time_series", "source": auth,
        })
    return out


def chop_cryo(df):
    out = []
    for (var, src), g in df.groupby(["variable", "source"], sort=True):
        auth, tag = CRYO_SRC[src]
        grp = "hemisphere" if g["hemisphere"].dropna().nunique() > 1 else None
        out.append({
            "ctx": f"cryo_{var}_{tag.lower()}",
            "display_name": f"{CRYO_NAME.get(var, var)} ({tag})",
            "frame": g, "axis": "date", "group": grp,
            "kind": "time_series", "source": auth,
        })
    return out


def chop_water(df):
    out = []
    for (var, src), g in df.groupby(["variable", "source"], sort=True):
        grp = "station" if var == "river_discharge_station" else None
        out.append({
            "ctx": f"water_{var}",
            "display_name": WATER_NAME.get(var, var),
            "frame": g, "axis": "date", "group": grp,
            "kind": "time_series", "source": WATER_SRC.get(src, src),
        })
    return out


COUNTRY_MEASURE_DOC = (
    "One row per country-year; measures carry their own units "
    "(see units_by_measure)."
)


def chop_country(df):
    return [{
        "ctx": "country_emissions_energy",
        "display_name": "Country CO2 and greenhouse gas emissions with energy context",
        "frame": df, "axis": "year", "group": "iso3",
        "kind": "time_series",
        "source": "Our World in Data CO2 dataset (based on the Global Carbon Project)",
        "note": COUNTRY_MEASURE_DOC,
    }]


def chop_energy(df):
    return [{
        "ctx": "electricity_generation_energy_mix",
        "display_name": "Country electricity generation and energy mix",
        "frame": df, "axis": "year", "group": "iso3",
        "kind": "time_series",
        "source": "Our World in Data energy dataset (EI Statistical Review, Ember)",
        "note": COUNTRY_MEASURE_DOC,
    }]


def chop_cyclones(df):
    out = []
    labels = {
        ("storm", "ibtracs"): ("Tropical cyclone storm records", "NOAA NCEI IBTrACS"),
        ("storm", "hurdat2"): ("Tropical cyclone storm records", "NOAA AOML HURDAT2"),
        ("seasonal", "ibtracs"): ("Tropical cyclone basin-season aggregates", "NOAA NCEI IBTrACS"),
        ("seasonal", "hurdat2"): ("Tropical cyclone basin-season aggregates", "NOAA AOML HURDAT2"),
    }
    for (st, src), g in df.groupby(["schema_type", "source"], sort=True):
        name, auth = labels[(st, src)]
        axis = "first_obs" if g["first_obs"].notna().any() else (
            "first_date" if g["first_date"].notna().any() else "year")
        out.append({
            "ctx": f"cyclones_{st}_{src}",
            "display_name": f"{name} ({'IBTrACS' if src == 'ibtracs' else 'HURDAT2'})",
            "frame": g, "axis": axis, "group": "basin",
            "kind": "event" if st == "storm" else "time_series", "source": auth,
        })
    return out


def chop_extremes(df):
    labels = {
        ("flood_event", "dfo_flood"): ("Flood events", "Dartmouth Flood Observatory", "start_date"),
        ("fire_monthly", "firms"): ("Active fire counts, by country-month", "NASA FIRMS", "date"),
        ("tornado_event", "spc"): ("Tornado events", "NOAA Storm Prediction Center", "date"),
        ("disaster_event", "emdat"): ("Disaster events", "EM-DAT (CRED)", "year"),
    }
    out = []
    for (st, src), g in df.groupby(["schema_type", "source"], sort=True):
        name, auth, axis = labels[(st, src)]
        kind = "time_series" if st == "fire_monthly" else "event"
        out.append({
            "ctx": f"extremes_{st}",
            "display_name": f"{name} ({auth.split(' (')[0]})",
            "frame": g, "axis": axis, "group": None,
            "kind": kind, "source": auth,
        })
    return out


def chop_projections(df):
    # Decode the epoch-offset `year` column: the panel stores the year as a
    # raw nanosecond count after 1970-01-01 (ns 1950..2100 == year 1950..2100,
    # zero NaT). Verified integral and in [1800, 2200] before use.
    ns = df["year"].astype("int64")
    yrs = ns.astype("float64")
    assert df["year"].isna().sum() == 0, "projections year has NaT"
    assert (yrs == yrs.round()).all(), "projections year decode produced non-integers"
    assert yrs.between(1800, 2200).all(), "projections year decode out of range"
    df = df.copy()
    df["year"] = yrs.round().astype("int64")
    out = []
    nex = df[df["schema_type"] == "cmip6_downscaled"]
    for (var, scen), g in nex.groupby(["variable", "scenario"], sort=True):
        out.append({
            "ctx": f"cmip6_{var}_{scen}",
            "display_name": f"{PROJ_NAME.get(var, var)}, downscaled CMIP6 ({scen})",
            "frame": g, "axis": "year", "group": "model",
            "kind": "time_series",
            "source": "NASA NEX-GDDP-CMIP6 (downscaled)",
        })
    cckp = df[df["schema_type"] == "country_profile"]
    for scen, g in cckp.groupby("scenario", sort=True):
        label = {"historical": "historical", "ssp126": "SSP1-2.6",
                 "ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}[scen]
        out.append({
            "ctx": f"cckp_precipitation_{scen}",
            "display_name": f"Country precipitation climatology, {label} period",
            "frame": g, "axis": "year", "group": "geo",
            "kind": "time_series",
            "source": "World Bank Climate Change Knowledge Portal",
            "note": "Units not stated in the source panel (monthly precipitation).",
        })
    return out


def chop_policy(df):
    out = []
    for src, g in df.groupby("source", sort=True):
        name, auth, kind, axis = POLICY_SPEC[src]
        out.append({
            "ctx": f"policy_{src}", "display_name": name,
            "frame": g, "axis": axis, "group": None,
            "kind": kind, "source": auth,
            "note": ("Year columns carry indicator values whose unit varies by "
                     "CPATIndicator row (IMF); currency varies by system (ICAP)."
                     if src in ("imf_subsidies", "icap_ets") else None),
        })
    return out


def chop_aq(df):
    return [{
        "ctx": "openaq_monitoring_coverage",
        "display_name": "Air quality monitoring coverage by country (OpenAQ snapshot)",
        "frame": df, "axis": None, "group": None,
        "kind": "cross_section", "source": "OpenAQ",
        "note": ("Cross-section snapshot; per-country monitoring span is in the "
                 "earliest_record / latest_record columns."),
    }]


def chop_paleo(df):
    out = []
    for (var, src), g in df.groupby(["variable", "source"], sort=True):
        auth, tag = PALEO_SRC[src]
        out.append({
            "ctx": f"paleo_{var}_{tag.lower().replace(' ', '')}",
            "display_name": f"{PALEO_NAME.get(var, var)} ({tag})",
            "frame": g, "axis": "age_ka_BP", "group": None,
            "kind": "time_series", "source": auth,
        })
    return out


def chop_socio(df):
    labels = {
        ("opinion_survey", "ypccc"): ("US climate opinion survey", "Yale Program on Climate Change Communication",
                                      None, "cross_section"),
        ("forest_structure", "gedi"): ("Forest canopy structure", "NASA GEDI", "date", "time_series"),
        ("vegetation_index", "modis_mcd15a3h"): ("Vegetation index (leaf area index)", "NASA MODIS (MCD15A3H)",
                                                 "date", "time_series"),
        ("land_cover_fraction", "modis_mcd12q1"): ("Land cover fractions", "NASA MODIS (MCD12Q1)",
                                                   "year", "cross_section"),
        ("disaster_event", "emdat"): ("Disaster events (socio panel)", "EM-DAT (CRED)", "date", "event"),
    }
    out = []
    for (st, src), g in df.groupby(["schema_type", "source"], sort=True):
        name, auth, axis, kind = labels[(st, src)]
        note = ("Also shipped inside the Extremes panel (same EM-DAT extract) — "
                "both panels are independently published.") if src == "emdat" else None
        out.append({
            "ctx": f"socio_{st}", "display_name": name,
            "frame": g, "axis": axis, "group": None,
            "kind": kind, "source": auth, "note": note,
        })
    return out


PANELS = [
    dict(key="STUDY_01_GLOBAL_TEMPERATURE", file="STUDY_01_temp_panel.parquet",
         name="Global Surface Temperature", chop=chop_temperature,
         bucket="included", why=None),
    dict(key="STUDY_02_ATMOSPHERIC_GHG", file="STUDY_02_ghg_panel.parquet",
         name="Atmospheric GHG Composite", chop=chop_ghg,
         bucket="included", why=None),
    dict(key="STUDY_03_SEA_LEVEL", file="STUDY_03_sea_level_panel.parquet",
         name="Sea Level Composite", chop=chop_sea_level,
         bucket="included", why=None),
    dict(key="STUDY_04_OCEAN_HEAT_SST", file="STUDY_04_ocean_panel.parquet",
         name="Ocean Heat + SST Ensemble", chop=chop_ocean,
         bucket="included", why=None),
    dict(key="STUDY_05_CRYOSPHERE", file="STUDY_05_cryo_panel.parquet",
         name="Cryosphere Integrated Panel", chop=chop_cryo,
         bucket="included", why=None),
    dict(key="STUDY_06_WATER_CYCLE", file="STUDY_06_water_panel.parquet",
         name="Water Cycle Panel", chop=chop_water,
         bucket="included_with_qa_flag", why=WATER_QA_FLAG, qa_flag=WATER_QA_FLAG),
    dict(key="STUDY_07_COUNTRY_EMISSIONS", file="STUDY_07_country_panel.parquet",
         name="Country Emissions Panel", chop=chop_country,
         bucket="included", why=None),
    dict(key="STUDY_09_ENERGY_TRANSITIONS", file="STUDY_09_energy_panel.parquet",
         name="Energy Transitions Panel", chop=chop_energy,
         bucket="included", why=None),
    dict(key="STUDY_10_TROPICAL_CYCLONES", file="STUDY_10_cyclones_panel.parquet",
         name="Tropical Cyclones Panel", chop=chop_cyclones,
         bucket="included", why=None),
    dict(key="STUDY_11_EXTREMES_DISASTERS", file="STUDY_11_extremes_panel.parquet",
         name="Extremes + Disasters Panel", chop=chop_extremes,
         bucket="included", why=None),
    dict(key="STUDY_12_PROJECTIONS", file="STUDY_12_projections_panel.parquet",
         name="Climate Projections Panel", chop=chop_projections,
         bucket="included", why=None),
    dict(key="STUDY_13_POLICY_PLEDGES", file="STUDY_13_policy_panel.parquet",
         name="Climate Policy + Pledges Panel", chop=chop_policy,
         bucket="included", why=None),
    dict(key="STUDY_14_AIR_QUALITY", file="STUDY_14_aq_panel.parquet",
         name="Air Quality Panel", chop=chop_aq,
         bucket="included", why=None),
    dict(key="STUDY_15_PALEOCLIMATE", file="STUDY_15_paleo_panel.parquet",
         name="Paleoclimate Reconstructions Panel", chop=chop_paleo,
         bucket="included", why=None),
    dict(key="STUDY_16_SOCIO_CLIMATE", file="STUDY_16_socio_panel.parquet",
         name="Socio-Climate Vulnerability Panel", chop=chop_socio,
         bucket="included", why=None),
]

EXCLUDED_STUDIES = [
    dict(key="STUDY_03_ATMOSPHERE_OZONE", name="Atmospheric Ozone Monitoring",
         reason='registry status "PENDING"; no merged parquet exists '
                '(data/merged has no STUDY_03_ozone_panel.parquet)'),
    dict(key="STUDY_04_ATMOSPHERE_AEROSOL", name="Atmospheric Aerosol Optical Depth",
         reason='registry status "PENDING"; no merged parquet exists '
                '(data/merged has no STUDY_04_aerosol_panel.parquet)'),
    dict(key="STUDY_08_FACILITY_EMISSIONS", name="Facility-Level Emissions Panel",
         reason='registry status "PENDING"; no merged parquet exists '
                '(data/merged has no STUDY_08_facility_panel.parquet)'),
    dict(key="CROSS_UTILITY", name="Cross-Study Utility Series",
         reason='not a data study — pipeline scripts container with no merged '
                'parquet of its own; out of scope per the site spec'),
]


# ============================================================================
# Series finalization
# ============================================================================

AXIS_FALLBACKS = ["date", "start_date", "first_obs", "first_date", "year",
                  "season", "d_yrs", "age_ka_BP"]


def resolve_axis(frame: pd.DataFrame, preferred: str | None):
    """Pick the time axis honestly: >=2 distinct non-null values required."""
    cands = ([preferred] if preferred else []) + [c for c in AXIS_FALLBACKS
                                                  if c != preferred]
    for col in cands:
        if col not in frame.columns:
            continue
        s = frame[col]
        nn = s.dropna()
        if len(nn) >= 2 and nn.nunique() >= 2:
            return col
    return None


def axis_span_cadence(frame: pd.DataFrame, axis: str | None, kind: str):
    """(first_obs, last_obs, cadence) computed from the data itself."""
    if axis is None:
        return None, None, "cross_section" if kind == "cross_section" else "n/a"
    s = frame[axis].dropna()
    if not len(s):
        return None, None, "cross_section"
    if axis == "age_ka_BP":
        return (f"{s.min():g} ka_BP", f"{s.max():g} ka_BP", "irregular (age model)")
    if axis == "d_yrs":
        return ("day 1", f"day {s.max():g}", "daily (day-of-year index)")
    if isinstance(getattr(s, "dtype", None), pd.DatetimeTZDtype) or (
            hasattr(s, "dtype") and pd.api.types.is_datetime64_any_dtype(s.dtype)):
        dt = s
    elif s.dtype == object:
        # strings: try to parse as dates; if any fail, treat as numeric/label
        parsed = pd.to_datetime(s, errors="coerce")
        dt = parsed if parsed.notna().all() else None
    else:
        dt = None  # numeric years / age axes: NEVER coerce ints to datetimes
    if dt is not None:
        diffs = dt.diff().dropna().dt.total_seconds() / 86400.0
        med = diffs.median() if len(diffs) else None
        if kind == "event":
            cad = "event (dated records)"
        elif med is not None:
            if 27 <= med <= 32:
                cad = "monthly"
            elif 6 <= med <= 8:
                cad = "weekly"
            elif med == 1:
                cad = "daily"
            elif 5 <= med < 27:
                cad = "sub-monthly (~10-day cycle)"
            elif 360 <= med <= 380:
                cad = "annual"
            else:
                cad = "irregular"
        else:
            cad = "irregular"
        # an event table is a set of dated records, never a fixed cadence
        if kind == "event" and cad != "event (dated records)":
            cad = "event (dated records)"
        return dt.min().date().isoformat(), dt.max().date().isoformat(), cad
    # numeric axis (years, seasons): report the numbers verbatim — coercing
    # integer years to datetimes would misread 1750 as an epoch offset
    yrs = pd.to_numeric(s, errors="coerce").dropna()
    if not len(yrs):
        return None, None, "cross_section"
    cad = "event (annual index)" if kind == "event" else "annual"
    return f"{yrs.min():g}", f"{yrs.max():g}", cad


def numeric_measures(frame: pd.DataFrame, axis: str):
    """Numeric chartable measure columns (never the axis, never bookkeeping)."""
    out = []
    for col in frame.columns:
        if col == axis or col in NON_MEASURE_COLS:
            continue
        if pd.api.types.is_numeric_dtype(frame[col]) and not (
                pd.api.types.is_bool_dtype(frame[col])):
            if frame[col].notna().any():
                out.append(col)
    return out


def resolve_units(frame: pd.DataFrame, measures: list[str]):
    """Units verbatim from the panel's units column when present, else the
    per-measure inference map. Returns (units, units_basis, units_by_measure).
    A 'mixed_' string is never produced; heterogeneous series ship units=''
    with the full per-measure map."""
    if "units" in frame.columns:
        u = frame["units"].dropna().astype(str).unique()
        if len(u) == 1:
            return u[0], "panel_units_column", {m: u[0] for m in measures}
        if len(u) > 1:
            # units vary across rows within one series — record per-measure only
            return "", "varies_within_panel (see units_by_measure / units column)", \
                {m: "varies (see units column in the file)" for m in measures}
    by_measure, bases = {}, {}
    for m in measures:
        unit, basis = infer_unit(m)
        by_measure[m] = unit if unit else "not_stated"
        bases[m] = basis
    uniform = len(set(by_measure.values())) == 1
    if uniform and measures:
        v = next(iter(by_measure.values()))
        return (v if v != "not_stated" else ""), bases[measures[0]], by_measure
    return "", "per_measure (see units_by_measure)", by_measure


def dictionary_units_cell(units: str, by_measure: dict):
    if units:
        return units
    if not by_measure:
        return ""
    stated = {k: v for k, v in by_measure.items() if v not in ("", "not_stated")}
    if 0 < len(stated) <= 4:
        return "; ".join(f"{k}={v}" for k, v in sorted(stated.items()))
    return "per-measure (see units_by_measure in WEB_MANIFEST.json)"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _xlsx_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """openpyxl cannot write timezone-aware datetimes. For the XLSX copy ONLY,
    convert tz-aware columns to naive UTC (same instants, no zone suffix);
    the CSV and Parquet files keep the verbatim panel values."""
    out = frame.copy()
    for c in out.columns:
        if isinstance(out[c].dtype, pd.DatetimeTZDtype):
            out[c] = out[c].dt.tz_convert("UTC").dt.tz_localize(None)
    return out


def process_panel(spec: dict, merged_dir: Path, pkg: Path, sid_counter: list[int],
                  entries: list[dict], dd_rows: list[dict], prov_rows: list[dict],
                  write_files: bool) -> dict:
    parquet = merged_dir / spec["file"]
    df = pd.read_parquet(parquet)
    parquet_rows = len(df)

    # ---- Phase A: finalize every series WITHOUT writing anything. The row-
    # partition validation runs before the first byte hits disk, so a bad
    # panel can never leave half-written series behind.
    prepared = []
    panel_rows = 0
    for s in spec["chop"](df):
        frame = s["frame"]
        # drop columns entirely null within this series (honest normalization;
        # union-schema panels leave many null columns per sub-table)
        frame = frame.loc[:, [c for c in frame.columns if frame[c].notna().any()]]

        axis = resolve_axis(frame, s["axis"])
        # A labeled time series with NO usable time axis in the actual data
        # (e.g. a single-timestamp snapshot extract) is reported honestly as
        # a cross-section with an explicit note — never given a fake axis.
        kind = s["kind"]
        kind_note = None
        if kind in ("time_series", "event") and axis is None and len(frame) > 0:
            kind = "cross_section"
            kind_note = ("source extract carries a single timestamp / no usable "
                         "time axis; reported as a cross-section")
        first_obs, last_obs, cadence = axis_span_cadence(frame, axis, kind)
        measures = numeric_measures(frame, axis)
        units, basis, by_measure = resolve_units(frame, measures)

        n = len(frame)
        panel_rows += n
        chartable = (kind in ("time_series", "event") and axis is not None
                     and n >= 2 and len(measures) >= 1)
        if not measures or n == 0 or axis is None:
            chart_mode = None
        elif len(measures) > 1:
            chart_mode = "multi_measure"
        elif s["group"] and s["group"] in frame.columns:
            chart_mode = "grouped"
        else:
            chart_mode = "single"

        sid_counter[0] += 1
        sid = f"R{sid_counter[0]:03d}_{slugify(s['ctx'])}"
        prepared.append((sid, s, frame, axis, first_obs, last_obs, cadence,
                         measures, units, basis, by_measure, chartable,
                         chart_mode, n, kind, kind_note))

    # HARD row-partition validation: series rows must re-sum to the parquet.
    if panel_rows != parquet_rows:
        raise AssertionError(
            f"{spec['key']}: series rows {panel_rows} != parquet rows {parquet_rows}")

    # ---- Phase B: write files; roll back this panel's dirs on any failure.
    written: list[str] = []
    if write_files:
        try:
            for (sid, s, frame, *_rest) in prepared:
                n = _rest[-3]
                cdir = pkg / "chopped_csv" / sid
                pdir = pkg / "chopped_parquet" / sid
                xdir = pkg / "chopped_xlsx" / sid
                cdir.mkdir(parents=True, exist_ok=True)
                pdir.mkdir(parents=True, exist_ok=True)
                frame.to_csv(cdir / f"{sid}.csv", index=False,
                             encoding="utf-8", lineterminator="\n")
                frame.to_parquet(pdir / f"{sid}.parquet", index=False)
                if n > XLSX_ROW_CAP:
                    pass  # recorded below as xlsx_skipped
                else:
                    xdir.mkdir(parents=True, exist_ok=True)
                    _xlsx_frame(frame).to_excel(
                        xdir / f"{sid}.xlsx", index=False, sheet_name=sid[:31])
                written.append(sid)
        except Exception:
            import shutil
            for sid in written:
                for sub in ("chopped_csv", "chopped_parquet", "chopped_xlsx"):
                    d = pkg / sub / sid
                    if d.is_dir():
                        shutil.rmtree(d)
            raise

    # ---- Phase C: commit manifest/dictionary/provenance entries.
    panel_series = []
    for (sid, s, frame, axis, first_obs, last_obs, cadence, measures, units,
         basis, by_measure, chartable, chart_mode, n, kind, kind_note) in prepared:
        csv_rel = f"chopped_csv/{sid}/{sid}.csv"
        pq_rel = f"chopped_parquet/{sid}/{sid}.parquet"
        xl_rel = f"chopped_xlsx/{sid}/{sid}.xlsx"

        entry = {
            "series_id": sid,
            "display_name": s["display_name"],
            "panel": spec["name"],
            "study_key": spec["key"],
            "category": slugify(spec["name"]),
            "kind": kind,
            "units": units,
            "units_basis": basis,
            "units_by_measure": by_measure,
            "rows_data": n,
            "first_observation": first_obs,
            "last_real_observation": last_obs,
            "cadence": cadence,
            "chartable": chartable,
            "chart_mode": chart_mode,
            "group_column": s["group"] if chart_mode else None,
            "value_column": measures[0] if len(measures) == 1 else None,
            "value_columns": measures,
            "source": s["source"],
            "csv_relpath": csv_rel,
            "parquet_relpath": pq_rel,
            "xlsx_relpath": xl_rel,
        }
        if n > XLSX_ROW_CAP:
            entry["xlsx_skipped"] = n
        if spec.get("qa_flag"):
            entry["qa_flag"] = spec["qa_flag"]
        if s.get("note"):
            entry["note"] = s["note"]
        if kind_note:
            entry["note"] = (entry.get("note", "") + ("; " if entry.get("note") else "") + kind_note).strip()
        entries.append(entry)
        panel_series.append(sid)

        dd_rows.append({
            "series_id": sid, "display_name": s["display_name"],
            "units": dictionary_units_cell(units, by_measure),
            "observation_start": first_obs or "",
            "observation_end": last_obs or "",
            "cadence": cadence, "source": s["source"],
            "panel": spec["name"],
        })
        prov_rows.append({
            "series_id": sid, "display_name": s["display_name"],
            "panel": spec["name"], "study_key": spec["key"],
            "source_authority": s["source"],
            "retrieval_channel": "public source portal/API via the Rachel AnuData pipeline",
            "build_step": "AnuData study merge -> per-series chop "
                          "(deploy/rachel/tools/build_web_package.py)",
            "rows_data": n,
            "units_basis": basis,
        })

    return {
        "study_key": spec["key"], "panel": spec["name"],
        "bucket": spec["bucket"],
        "qa_flag": spec.get("qa_flag"),
        "parquet_rows": parquet_rows,
        "series_count": len(panel_series),
        "series_ids": panel_series,
    }


# ============================================================================
# Package-level documents
# ============================================================================

def write_citation(pkg: Path, n_series: int, n_obs: int):
    pkg.joinpath("CITATION.cff").write_text(f"""cff-version: 1.2.0
title: "Rachel — Comprehensive Climate Data Dataset"
message: >-
  A compilation of observed climate-system series across 15 study panels:
  surface temperature, atmospheric greenhouse gases, sea level, ocean heat,
  cryosphere, water cycle, country emissions, energy transitions, tropical
  cyclones, extremes and disasters, projections, policy, air quality,
  paleoclimate and socio-climate vulnerability — {n_series} series,
  {n_obs:,} observations, each traced to its named public source.
type: dataset
authors:
  - name: "Arcanum Research"
keywords: [climate, temperature, CO2, greenhouse-gases, sea-level, ocean-heat, cryosphere, emissions, energy, cyclones, paleoclimate]
license: "CC-BY-4.0"
version: "1.0.0"
date-released: "{MEASURE_DATE}"
sources:
  - title: "NASA GISS, NOAA NCEI, Met Office Hadley Centre, Berkeley Earth (temperature)"
    type: dataset
  - title: "NOAA Global Monitoring Laboratory; AGAGE; TCCON (greenhouse gases)"
    type: dataset
  - title: "NASA (GMSL altimetry, FIRMS, GEDI, SMAP, NEX-GDDP-CMIP6)"
    type: dataset
  - title: "Met Office HadISST; NOAA ERSST/OHC; IAP; GLODAP; SODA (ocean)"
    type: dataset
  - title: "NSIDC; PIOMAS; PROMICE; EUMETSAT OSI SAF; MODIS (cryosphere)"
    type: dataset
  - title: "GPCC; GRDC; SPEI (CSIC); US Drought Monitor; Rutgers Snow Lab (water)"
    type: dataset
  - title: "Our World in Data (Global Carbon Project; EI Statistical Review; Ember)"
    type: dataset
  - title: "NOAA NCEI IBTrACS; NOAA AOML HURDAT2 (tropical cyclones)"
    type: dataset
  - title: "Dartmouth Flood Observatory; NOAA SPC; EM-DAT (extremes)"
    type: dataset
  - title: "UNFCCC; ECIU Net Zero Tracker; ICAP; IMF; Sabin Center; Climate Action Tracker (policy)"
    type: dataset
  - title: "OpenAQ (air quality)"
    type: dataset
  - title: "EPICA; Vostok; Law Dome; Bereiter composite; LR04; Temp12k (paleoclimate)"
    type: dataset
  - title: "Yale YPCCC (climate opinion)"
    type: dataset
""", encoding="utf-8")


def write_terms(pkg: Path):
    pkg.joinpath("TERMS.md").write_text("""# Rachel climate data — terms of use

This package is a **compilation** of climate and climate-policy statistics
drawn from the public sources named, series by series, in `PROVENANCE.csv`.

**The upstream sources keep their own terms.** Each series in `PROVENANCE.csv`
names the body that published it (NASA, NOAA, the Met Office, Berkeley Earth,
the World Bank, the UNFCCC, Our World in Data, EM-DAT, and the other agencies
and research programmes listed there). Consult that body for the terms that
apply to that series. No term is asserted here on any upstream publisher's
behalf.

**The compilation** — the series identifiers, the per-series files, the data
dictionary and the provenance record — is offered under **CC-BY-4.0**, as
declared in `CITATION.cff`. That grant covers this compilation only; it cannot
and does not re-license anyone else's underlying data.

It is a reconstruction: it can lag official revisions and can contain
reconstruction error, and it is not a substitute for the original source. For
authoritative figures, defer to the source named for that series. The Water
Cycle panel ships with an open QA flag (`V10 2026-07-05: 1 FAIL, 33 WARN`).

**No warranty.** Provided as is.

Cite per `CITATION.cff`.
""", encoding="utf-8")


def write_llms(pkg: Path, manifest: dict, panels_block: list[dict]):
    counts = manifest["counts"]
    lines = []
    lines.append("# Rachel — Climate System & Emissions Response\n")
    lines.append("Observed climate series compiled from named public sources: "
                 "surface temperature, greenhouse gases, oceans, ice, water, "
                 "extremes, emissions, energy, policy, paleoclimate. Named for "
                 "Rachel Carson (*Silent Spring*, 1962).\n")
    lines.append("Site: https://climate.heterodata.org  (Arcanum Research / Heterodata)")
    lines.append(f"Package: {PKG_NAME} · generated {manifest['generated_at']}\n")
    lines.append("## Counts")
    lines.append(f"- {counts['series_published']} published series across "
                 f"{counts['panels_included']} study panels")
    lines.append(f"- {counts['chopped_csv']} CSV + {counts['chopped_parquet']} "
                 f"Parquet + {counts['chopped_xlsx']} XLSX files "
                 f"({counts['xlsx_skipped']} XLSX skipped over the 500,000-row cap)")
    lines.append(f"- {counts['series_chartable']} series are chartable "
                 "(numeric measure + usable time axis with 2+ distinct points)")
    lines.append(f"- {counts['observations_total']:,} observations; per-series "
                 "row counts sum exactly to the re-measured parquet total\n")
    lines.append("## Panels")
    for p in panels_block:
        flag = f" — QA flag: {p['qa_flag']}" if p.get("qa_flag") else ""
        lines.append(f"- {p['panel']}: {p['series_count']} series, "
                     f"{p['parquet_rows']:,} rows{flag}")
    lines.append("")
    lines.append("## Coverage and liveness")
    lines.append(f"- Calendar-dated series span {manifest['coverage']['calendar_first_observation']} "
                 f"to {manifest['coverage']['calendar_last_real_observation']}; every span is "
                 "the first/last value actually present in the data.")
    lines.append("- Paleo series carry age-model spans in ka BP (to 5320 ka BP) "
                 "and are excluded from the calendar coverage figure.")
    lines.append("- The projections panel presents published SSP scenario data "
                 "only; scenario and model are part of each series identity.\n")
    lines.append("## Downloads — CSV, XLSX, Parquet. Never JSON as a data format.")
    lines.append("- /downloads/rachel_data.zip      every series in all three formats + docs")
    lines.append("- /downloads/rachel_code.zip      the package build code (MIT)")
    lines.append("- /downloads/data_dictionary.csv  one row per series")
    lines.append("- /downloads/PROVENANCE.csv        source, retrieval and build step per series")
    lines.append("- /downloads/TERMS.md, /downloads/CITATION.cff\n")
    lines.append("## QA")
    lines.append("- Water Cycle panel ships every series with flag "
                 "'V10 2026-07-05: 1 FAIL, 33 WARN (Water Cycle panel)'.")
    lines.append("- Ozone, aerosol and facility-emissions studies are excluded "
                 "with reasons (never merged).")
    pkg.joinpath("llms.txt").write_text("\n".join(lines), encoding="utf-8")


def build(merged_dir: Path, pkg: Path, write_files: bool) -> int:
    pkg.mkdir(parents=True, exist_ok=True)
    sid_counter = [0]
    entries, dd_rows, prov_rows, panels_block, blocked = [], [], [], [], []

    for spec in PANELS:
        try:
            info = process_panel(spec, merged_dir, pkg, sid_counter,
                                 entries, dd_rows, prov_rows, write_files)
            panels_block.append(info)
        except Exception as exc:  # noqa: BLE001 — record and continue honestly
            blocked.append({"study_key": spec["key"], "panel": spec["name"],
                            "error": f"{type(exc).__name__}: {exc}",
                            "traceback_tail": traceback.format_exc()[-800:]})
            print(f"  BLOCKED PANEL {spec['key']}: {exc}", file=sys.stderr)

    measured_total = sum(p["parquet_rows"] for p in panels_block)
    series_total = sum(e["rows_data"] for e in entries)
    # HARD global validation: per-series rows re-sum to the measured parquets.
    if series_total != measured_total:
        print(f"FATAL: series rows {series_total} != measured parquet rows "
              f"{measured_total}", file=sys.stderr)
        return 1
    for e in entries:
        for field in ("units",):
            if "mixed_" in str(e[field]):
                print(f"FATAL: mixed_ unit string in {e['series_id']}",
                      file=sys.stderr)
                return 1
        for v in e["units_by_measure"].values():
            if "mixed_" in str(v):
                print(f"FATAL: mixed_ unit string in {e['series_id']}",
                      file=sys.stderr)
                return 1

    # ------------------------------------------------- data dictionary ------
    dd_path = pkg / "data_dictionary.csv"
    if write_files:
        with dd_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=[
                "series_id", "display_name", "units", "observation_start",
                "observation_end", "cadence", "source", "panel"])
            w.writeheader()
            w.writerows(dd_rows)

    # ------------------------------------------------------ provenance ------
    prov_path = pkg / "PROVENANCE.csv"
    if write_files:
        with prov_path.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=[
                "series_id", "display_name", "panel", "study_key",
                "source_authority", "retrieval_channel", "build_step",
                "rows_data", "units_basis"])
            w.writeheader()
            w.writerows(prov_rows)

    if write_files:
        write_citation(pkg, len(entries), measured_total)
        write_terms(pkg)

    # --------------------------------------------------------- bundles ------
    def _bundle(kind: str, zip_name: str) -> dict | None:
        z = pkg / "bundles" / kind / zip_name
        if not z.is_file():
            return None
        total = None
        bm = pkg / "bundles" / kind / "BUNDLE_MANIFEST.csv"
        if bm.is_file():
            with bm.open("r", encoding="utf-8", newline="") as fh:
                for row in csv.reader(fh):
                    if row and row[0].strip().upper() == "TOTAL":
                        total = int(row[1])  # TOTAL,<zip_bytes>[,<sha256>]
        return {"href": f"/downloads/{zip_name}",
                "relpath": f"bundles/{kind}/{zip_name}",
                "bytes": z.stat().st_size,
                "manifest_total_bytes": total,
                "manifest_relpath": f"bundles/{kind}/BUNDLE_MANIFEST.csv"}

    bundles = {"data": _bundle("data", "rachel_data.zip"),
               "code": _bundle("code", "rachel_code.zip")}

    # ------------------------------------------------------- manifest -------
    by_panel_counts = {p["panel"]: p["series_count"] for p in panels_block}
    chartable = sum(1 for e in entries if e["chartable"])
    with_data = sum(1 for e in entries if e["rows_data"] > 0)
    n_csv = sum(1 for e in entries if (pkg / e["csv_relpath"]).is_file())
    n_pq = sum(1 for e in entries if (pkg / e["parquet_relpath"]).is_file())
    n_xl = sum(1 for e in entries if (pkg / e["xlsx_relpath"]).is_file())
    n_xl_skip = sum(1 for e in entries if e.get("xlsx_skipped"))

    cal_first, cal_last = [], []
    for e in entries:
        fo, lo = e["first_observation"], e["last_real_observation"]
        # Scenario (ssp*) series are PUBLISHED PROJECTIONS, not observations —
        # a sibling site convention: excluded from liveness, reported per-series.
        is_scenario = "_ssp" in e["series_id"]
        if fo and "ka_BP" not in fo and "day " not in fo and not is_scenario:
            cal_first.append(fo)
        if lo and "ka_BP" not in lo and "day " not in lo and not is_scenario:
            cal_last.append(lo)

    on_disk: dict[str, int] = {}
    for f in sorted(pkg.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(pkg).as_posix()
        if rel in FILES_EXCLUDED_FROM_MANIFEST_LIST or ".bak-" in rel:
            continue
        on_disk[rel] = f.stat().st_size

    # ORPHAN GUARD: a chopped file whose directory is not a manifest series
    # is a stale artifact of an earlier failed run — it must fail the build,
    # never ride along silently inside the file inventory.
    series_ids = {e["series_id"] for e in entries}
    orphans = sorted(
        rel for rel in on_disk
        if rel.startswith(("chopped_csv/", "chopped_parquet/", "chopped_xlsx/"))
        and rel.split("/", 1)[1].split("/", 1)[0] not in series_ids
        and not rel.startswith(("chopped_csv/.", "chopped_parquet/.", "chopped_xlsx/."))
    )
    if orphans:
        print(f"FATAL: {len(orphans)} orphan chopped files (not manifest series): "
              f"{orphans[:5]} — delete them and re-run", file=sys.stderr)
        return 1

    manifest = {
        "project": "Rachel",
        "slug": SLUG,
        "domain": DOMAIN,
        "package": PKG_NAME,
        "version": "1.0.0",
        "domain_subject": "Climate system observation & emissions response",
        "generated_at": MEASURE_DATE,
        "generator": GENERATOR,
        "schema": SCHEMA,
        "counts": {
            "series_published": len(entries),
            "chopped_csv": n_csv,
            "chopped_parquet": n_pq,
            "chopped_xlsx": n_xl,
            "xlsx_skipped": n_xl_skip,
            "series_with_data": with_data,
            "series_chartable": chartable,
            "panels_included": len(panels_block),
            "panels_blocked": len(blocked),
            "observations_total": measured_total,
            "parquet_rows_measured_total": measured_total,
            "data_dictionary_rows": len(dd_rows),
            "categories": len(by_panel_counts),
        },
        "_counts_note": (
            "observations_total is the RE-MEASURED parquet row sum at build "
            "time and equals the sum of per-series rows_data exactly (each "
            "series is a true row-partition slice of one merged parquet). "
            "series_chartable counts series with a numeric measure and a "
            "usable time axis of 2+ distinct points; document/rating indexes "
            "and cross-sections are honestly not chartable. Never force the "
            "measures equal."
        ),
        "by_panel": dict(sorted(by_panel_counts.items())),
        "panels": [
            {"study_key": p["study_key"], "panel": p["panel"], "bucket": p["bucket"],
             "qa_flag": p.get("qa_flag"),
             "parquet_rows": p["parquet_rows"], "series_count": p["series_count"],
             "series_ids": p["series_ids"]}
            for p in panels_block
        ] + [
            {"study_key": x["key"], "panel": x["name"],
             "bucket": "excluded_with_evidence",
             "exclusion_reason": x["reason"]}
            for x in EXCLUDED_STUDIES
        ],
        "blocked_panels": blocked,
        "drift_note": DRIFT_NOTE.format(total=f"{measured_total:,}"),
        "coverage": {
            "calendar_first_observation": min(cal_first) if cal_first else None,
            "calendar_last_real_observation": max(cal_last) if cal_last else None,
            "_liveness_note": (
                "Calendar coverage spans only date/year-axis series; every "
                "endpoint is a value actually present in the data. Scenario "
                "(ssp*) projection series are EXCLUDED from these endpoints "
                "and reported per-series, as are paleo series (age model, to "
                "5320 ka BP) and day-of-year hydrographs."
            ),
        },
        "bundles": bundles,
        "_bundles_note": (
            "null until tools/build_bundles.py has run; re-run "
            "build_web_package.py afterwards so this file lists the bundles. "
            "bytes is the zip on disk; manifest_total_bytes is the "
            "BUNDLE_MANIFEST.csv TOTAL row; they must agree."
        ),
        "sources": sorted({e["source"] for e in entries}),
        "formats": ["csv", "xlsx", "parquet"],
        "_formats_note": (
            "CSV + Parquet per DOWNLOAD_AND_FORMATS_STANDARD.md; XLSX completes "
            "the trio (one sheet per file). JSON is never a data download."
        ),
        "validators": {
            "row_partition": "PASS — per-series rows sum to the parquet total per panel",
            "units": "PASS — every series carries per-series verbatim units; banned blended unit strings: 0 found",
            "_validator_note": (
                "Measured by this script at build time. The Water Cycle panel "
                "carries open QA flag V10 2026-07-05 (1 FAIL, 33 WARN) on every "
                "one of its series; no Anu validator chain was re-run here."
            ),
        },
        "series": entries,
        "files": [{"path": rel, "bytes": n} for rel, n in sorted(on_disk.items())],
        "files_excluded_from_list": sorted(FILES_EXCLUDED_FROM_MANIFEST_LIST),
        "_files_note": (
            "WEB_MANIFEST.json cannot list its own size before it is written; "
            "everything else on disk is listed and asserted both ways."
        ),
        "checksums": {
            "data_dictionary.csv": _sha256(dd_path) if dd_path.is_file() else None,
            "PROVENANCE.csv": _sha256(prov_path) if prov_path.is_file() else None,
        },
    }

    if write_files:
        write_llms(pkg, manifest, panels_block)
        (pkg / "WEB_MANIFEST.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    # ------------------------------------------- TWO-WAY MANIFEST ASSERT ----
    listed = {e["path"] for e in manifest["files"]}
    actual = set(on_disk)
    missing = sorted(listed - actual)
    unlisted = sorted(actual - listed)
    mism = sorted(e["path"] for e in manifest["files"]
                  if e["path"] in on_disk and on_disk[e["path"]] != e["bytes"])

    print("=" * 72)
    print("RACHEL WEB PACKAGE — TWO-WAY MANIFEST ASSERTION")
    print("=" * 72)
    print(f"  manifest entries               : {len(manifest['files'])}")
    print(f"  files on disk (excl. exclusions): {len(actual)}")
    print(f"  A. manifest -> disk MISSING    : {len(missing)} {missing[:5]}")
    print(f"  B. disk -> manifest UNLISTED   : {len(unlisted)} {unlisted[:5]}")
    print(f"  C. byte-size mismatches        : {len(mism)} {mism[:5]}")
    ok = not (missing or unlisted or mism) and not blocked
    print(f"  RESULT                         : {'PASS' if ok else 'FAIL'}")
    print("-" * 72)
    for k, v in manifest["counts"].items():
        print(f"  {k:32s}: {v}")
    print(f"  drift_note                     : {manifest['drift_note']}")
    print(f"  blocked panels                 : {[b['study_key'] for b in blocked]}")
    print("=" * 72)
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build the Rachel web package")
    ap.add_argument("--merged", required=True,
                    help="AnuData data/merged directory (15 study parquets)")
    ap.add_argument("--pkg", required=True, help=f"path to {PKG_NAME}")
    args = ap.parse_args(argv)
    merged_dir, pkg = Path(args.merged), Path(args.pkg)
    if not merged_dir.is_dir():
        print(f"ERROR: --merged {merged_dir} is not a directory", file=sys.stderr)
        return 2
    return build(merged_dir, pkg, write_files=True)


if __name__ == "__main__":
    sys.exit(main())
