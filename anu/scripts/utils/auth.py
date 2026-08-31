"""
Credential helpers for authenticated public sources.

All credentials are read from environment variables (or an optional .env file
at the package root). No internal key stores are referenced.

Env vars:
    NASA_API_KEY       api.nasa.gov (rate boost; optional)
    EARTHDATA_TOKEN    NASA Earthdata Login bearer JWT (NSIDC/MERRA-2/OCO-2/
                       MODIS/GHRSST/SMAP/GPM/GRACE/FIRS/ICESat-2 downloads)
    OPENAQ_API_KEY     OpenAQ v3
    FIRMS_MAP_KEY      NASA FIRMS
    COPERNICUS_CDS_URL / COPERNICUS_CDS_KEY   Copernicus CDS (or ~/.cdsapirc)

Free signups:
    Earthdata  https://urs.earthdata.nasa.gov/
    OpenAQ     https://docs.openaq.org/ (API key via account)
    FIRMS      https://firms.modaps.eosdis.nasa.gov/api/map_key/
    CDS        https://cds.climate.copernicus.eu/
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict

_LOADED = False


def load_keys(verbose: bool = False) -> None:
    """Idempotent: load an optional .env at the package root (never required)."""
    global _LOADED
    if _LOADED:
        return
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if env_file.exists():
        try:
            from dotenv import load_dotenv
            load_dotenv(env_file, override=False)
            if verbose:
                print(f"[auth] loaded optional {env_file}")
        except ImportError:
            if verbose:
                print("[auth] python-dotenv not installed; using process env only")
    _LOADED = True


def get(key: str, required: bool = True) -> str:
    load_keys()
    val = os.getenv(key, "").strip()
    if required and not val:
        raise RuntimeError(
            f"Required credential env var '{key}' is missing or empty. "
            f"See the docstring of this module for where to obtain it."
        )
    return val


# ---------- per-service helpers ----------

def nasa_api_key() -> str:
    return get("NASA_API_KEY", required=False)


def earthdata_token() -> str:
    return get("EARTHDATA_TOKEN")


def earthdata_headers() -> Dict[str, str]:
    return {"Authorization": f"Bearer {earthdata_token()}"}


def openaq_api_key() -> str:
    return get("OPENAQ_API_KEY")


def openaq_headers() -> Dict[str, str]:
    return {"X-API-Key": openaq_api_key()}


def firms_map_key() -> str:
    return get("FIRMS_MAP_KEY")


def firms_url_with_key(url_template: str) -> str:
    return url_template.format(MAP_KEY=firms_map_key())


def cds_credentials() -> Dict[str, str]:
    """Prefer letting cdsapi.Client() pick up ~/.cdsapirc; explicit override helper."""
    return {"url": get("COPERNICUS_CDS_URL"), "key": get("COPERNICUS_CDS_KEY")}


def noaa_cdo_token(required: bool = True) -> str:
    return get("NOAA_CDO_TOKEN", required=required)


def eia_api_key(required: bool = True) -> str:
    return get("EIA_API_KEY", required=required)


if __name__ == "__main__":
    for name in ["EARTHDATA_TOKEN", "OPENAQ_API_KEY", "FIRMS_MAP_KEY"]:
        print(f"  {name:<18}:", "set" if os.getenv(name) else "not set")
