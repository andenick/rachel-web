# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
Unit conventions and conversions, backed by `pint`.

SI internal where practical. Common conversions exposed as functions for clarity.
"""

from __future__ import annotations

try:
    import pint
    UREG = pint.UnitRegistry()
    UREG.define("tonne = 1000 * kilogram = t")
    UREG.define("gigatonne = 1e9 * tonne = Gt")
    UREG.define("megatonne = 1e6 * tonne = Mt")
    UREG.define("ZJ = 1e21 * joule")
    UREG.define("EJ = 1e18 * joule")
    UREG.define("TWh = 1e12 * watt_hour")
    Q_ = UREG.Quantity
    PINT_AVAILABLE = True
except ImportError:  # pragma: no cover
    UREG = None
    Q_ = None
    PINT_AVAILABLE = False


# ---------- conversion shortcuts (no pint required) ----------

def kelvin_to_celsius(k: float) -> float:
    return k - 273.15


def celsius_to_kelvin(c: float) -> float:
    return c + 273.15


def ppm_to_ppb(ppm: float) -> float:
    return ppm * 1000.0


def ppb_to_ppm(ppb: float) -> float:
    return ppb / 1000.0


def gt_co2_to_gt_c(gt_co2: float) -> float:
    """Convert Gt CO2 to Gt C using molecular mass ratio 12/44."""
    return gt_co2 * (12.0 / 44.0)


def gt_c_to_gt_co2(gt_c: float) -> float:
    return gt_c * (44.0 / 12.0)


def twh_to_ej(twh: float) -> float:
    """1 TWh = 3.6e15 J = 3.6e-3 EJ."""
    return twh * 3.6e-3


def ej_to_twh(ej: float) -> float:
    return ej / 3.6e-3


def zj_to_yj(zj: float) -> float:
    """ZJ = 10^21 J; YJ = 10^24 J."""
    return zj * 1e-3


# ---------- GWP100 (IPCC AR6) for common GHGs ----------

GWP100_AR6 = {
    "CO2": 1.0,
    "CH4": 29.8,         # fossil methane; bio = 27.2
    "N2O": 273.0,
    "HFC-134a": 1530.0,
    "CF4": 7380.0,
    "SF6": 25200.0,
}


def to_co2e_mass(mass: float, gas: str, gwp_basis: str = "AR6_GWP100") -> float:
    if gwp_basis != "AR6_GWP100":
        raise NotImplementedError(f"Only AR6 GWP100 supported; got {gwp_basis}")
    if gas not in GWP100_AR6:
        raise KeyError(f"Unknown gas {gas}; supported: {list(GWP100_AR6)}")
    return mass * GWP100_AR6[gas]
