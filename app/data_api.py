"""app/data_api.py — read-only series API over the Rachel Anu web package.

Endpoints
    GET /api/series-list          the catalogue, grouped by study panel
    GET /api/series/{sid}         chart-ready traces for one series
    GET /api/northstar            the flagship temperature + CO2 explorer data
    GET /api/counts               the manifest's counts block, verbatim

NO FABRICATION. Every response is assembled from files in the mounted package:
``WEB_MANIFEST.json`` for metadata, the per-series CSV under ``chopped_csv/``
for values. A series that is not chartable returns an explicit, labelled "no
chart" payload — never an empty chart that looks like a flat line.

The data root is resolved in ``app/package.py`` and NOWHERE ELSE (see that
module's header: a sibling site defect ERW-2 shipped a site that returned 200 on every
route while serving nothing, because two modules disagreed about the path).

RACHEL-SPECIFIC MECHANICS (vs the scaffold site this was adapted from)
------------------------------------------------------------------------
* X AXIS. Rachel's chartable series do not share one time column: monthly and
  daily series key on ``date``, annual series on ``year``, cyclone-season
  aggregates on ``season``, paleoclimate reconstructions on ``age_ka_BP``, and
  event records on ``start_date``. The resolver below picks the FIRST column
  of ``X_CANDIDATES`` present in the file — an order, not a guess — and the
  axis LABEL is derived from the same column so a paleo chart is never drawn
  with an axis that says "Year".
* UNITS are the manifest's own strings, verbatim. Where units differ per
  measure (``units_basis = per_measure``), ``units_by_measure`` is returned so
  the client can label each measure; the y-axis label says so instead of
  inventing one blended unit string (banned by UNITS_VALIDATION_STANDARD.md).
"""
from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse

from app import package

router = APIRouter(prefix="/api", tags=["data"])

#: A 37-station CO2 panel or a 12-basin cyclone panel cannot be drawn as 37
#: lines. We chart the largest contributors and SAY SO in `capped_note`; we
#: never silently drop entities and never aggregate them into an invented total.
MAX_TRACES = 12

#: Ordered x-axis candidates. First present in the file wins; the label map
#: below keys off the SAME column, so the axis title always matches the data.
X_CANDIDATES = ["date", "year", "decimal_year", "season", "age_ka_BP",
                "start_date"]
X_LABELS = {
    "date": "Date",
    "year": "Year",
    "decimal_year": "Decimal year",
    "season": "Season",
    "age_ka_BP": "Age (ka BP)",
    "start_date": "Event date",
}

#: Why a non-chartable kind has no chart. Honest per-kind reasons, in the
#: manifest's own vocabulary (kinds observed: cross_section, document_index,
#: wide_by_year).
NO_CHART_REASONS = {
    "cross_section": "This series is a cross-section: one vintage with no time "
                     "axis, so there is nothing to chart over time. Download "
                     "it to work with it.",
    "document_index": "This entry is a document index, not an observation "
                      "series — it has no numeric measure to chart.",
    "wide_by_year": "This series is a wide-by-year table (one column per "
                    "year), not a long time series, so it has no single "
                    "measure axis to chart.",
    "empty": "This series is registered and published but its file contains "
             "0 data rows. Nothing is charted because there is nothing to "
             "chart.",
}

#: The north-star flagship pair (SITE_SPEC): the temperature ensemble and the
#: CO2 composite, charted together on the /explore page.
NORTHSTAR_TEMP = "R001_global_temperature_ensemble"
NORTHSTAR_CO2 = "R002_ghg_co2"


@router.get("/counts")
def counts():
    m = package.meta()
    return JSONResponse({
        "available": m.get("available", False),
        "counts": m.get("counts", {}),
        "by_panel": m.get("by_panel", {}),
        "coverage": m.get("coverage", {}),
    })


@router.get("/series-list")
def series_list():
    m = package.meta()
    if not m.get("available"):
        # Same SHAPE as the success path. An unmounted package must be
        # distinguishable from an empty one by the caller, not guessed at.
        return JSONResponse({"count": 0, "by_panel": {}, "available": False,
                             "error": "data package not mounted"}, status_code=503)
    out = []
    for s in m["series"]:
        out.append({
            "sid": s["series_id"],
            "title": s["display_name"],
            "panel": s["panel"],
            "study_key": s["study_key"],
            "category": s["category"],
            "units": s["units"],
            "source": s["source"],
            "kind": s["kind"],
            "cadence": s["cadence"],
            "chartable": s["chartable"],
            "rows": s["rows_data"],
            "start": s["first_observation"],
            "end": s["last_real_observation"],
        })
    by_panel: dict[str, list] = {}
    for s in out:
        by_panel.setdefault(s["panel"], []).append(s)
    return JSONResponse({"count": len(out), "available": True,
                         "by_panel": by_panel})


def _series_csv(sid: str) -> pd.DataFrame:
    """Read the per-series chopped CSV via the manifest's own relpath."""
    rec = package.series_index().get(sid)
    if rec is None:
        raise HTTPException(404, f"unknown series {sid}")
    rel = rec.get("csv_relpath") or f"chopped_csv/{sid}/{sid}.csv"
    src = package.PKG / rel
    if not src.is_file():
        raise HTTPException(404, f"no chopped CSV on disk for {sid}")
    return pd.read_csv(src)


def _x_column(df: pd.DataFrame, sid: str) -> str:
    for cand in X_CANDIDATES:
        if cand in df.columns:
            return cand
    raise HTTPException(
        500, f"no time-axis column resolvable for {sid} "
             f"(looked for {', '.join(X_CANDIDATES)})")


def _x_values(sub: pd.DataFrame, xcol: str) -> list:
    """x values, numeric where the column is numeric, string otherwise."""
    if pd.api.types.is_numeric_dtype(sub[xcol]):
        return [None if pd.isna(v) else float(v) for v in sub[xcol]]
    return [None if pd.isna(v) else str(v) for v in sub[xcol]]


def _numeric(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce")


def _y_values(sub: pd.DataFrame, col: str) -> list:
    return [None if pd.isna(v) else float(v) for v in _numeric(sub, col)]


@router.get("/series/{sid}")
def series_data(sid: str, measure: str | None = Query(default=None)):
    idx = package.series_index()
    rec = idx.get(sid)
    if rec is None:
        raise HTTPException(404, f"unknown series {sid}")

    base = {
        "sid": sid, "title": rec["display_name"], "unit": rec["units"],
        "units_by_measure": rec.get("units_by_measure") or {},
        "panel": rec["panel"], "category": rec["category"],
        "source": rec["source"], "kind": rec["kind"], "cadence": rec["cadence"],
        "chart_mode": rec["chart_mode"],
        "start": rec["first_observation"], "end": rec["last_real_observation"],
        "n_rows": rec["rows_data"],
        "downloads": {
            "csv": f"/downloads/series/{sid}.csv",
            "xlsx": f"/downloads/series/{sid}.xlsx",
            "parquet": f"/downloads/series/{sid}.parquet",
        },
    }

    if not rec["chartable"]:
        reason = NO_CHART_REASONS.get(
            rec["kind"], "Not chartable from the file as published.")
        return JSONResponse({**base, "traces": [], "no_chart_reason": reason})

    df = _series_csv(sid)
    xcol = _x_column(df, sid)

    measures = [c for c in (rec.get("value_columns") or []) if c in df.columns]
    chosen = rec.get("value_column")
    if chosen is None:
        chosen = measure if measure in measures else (measures[0] if measures else None)
    elif measure and measure in measures:
        chosen = measure
    if chosen is None:
        raise HTTPException(500, f"no measure column resolvable for {sid}")

    group = rec["group_column"] if rec["group_column"] in df.columns else None
    df = df[df[chosen].notna()]

    traces = []
    capped_note = None
    if group:
        n_groups = int(df[group].nunique())
        groups = df[group].dropna().astype(str).unique().tolist()
        if n_groups > MAX_TRACES:
            means = df.assign(_v=_numeric(df, chosen)).groupby(group)["_v"].apply(
                lambda s: s.abs().mean())
            groups = means.sort_values(ascending=False).head(MAX_TRACES).index.astype(str).tolist()
            capped_note = (f"Showing the {len(groups)} largest of {n_groups} "
                           f"{group} values by mean absolute {chosen}. "
                           f"The download contains all {n_groups}.")
        for g in groups:
            sub = df[df[group].astype(str) == g].sort_values(xcol)
            traces.append({
                "name": str(g),
                "x": _x_values(sub, xcol),
                "y": _y_values(sub, chosen),
            })
    elif rec["chart_mode"] == "multi_measure":
        sub = df.sort_values(xcol)
        for mcol in measures:
            traces.append({
                "name": mcol,
                "x": _x_values(sub, xcol),
                "y": _y_values(sub, mcol),
            })
    else:
        sub = df.sort_values(xcol)
        traces.append({
            "name": rec["display_name"],
            "x": _x_values(sub, xcol),
            "y": _y_values(sub, chosen),
        })

    units_label = rec["units"] or "units vary by measure — see the measure list"
    return JSONResponse({
        **base,
        "x_label": X_LABELS[xcol],
        "y_label": units_label,
        "measure": chosen,
        "measures": measures,
        "group_column": group,
        "capped_note": capped_note,
        "n_points": int(len(df)),
        "traces": traces,
    })


@router.get("/northstar")
def northstar():
    """The /explore flagship: temperature ensemble and CO2 on one frame.

    Temperature (R001, degC anomaly, 1850-2026, nine products) on the left
    axis; atmospheric CO2 (R002, ppm, 1958-2026) on the right axis, using the
    GLOBAL station rows of the composite and the deseasonalized measure when
    it exists there. Both halves come from the same chopped files the explorer
    serves — nothing here is precomputed, smoothed or invented, and if either
    flagship is absent from the package the endpoint says so with 503 rather
    than drawing half a north-star.
    """
    idx = package.series_index()
    temp_rec, co2_rec = idx.get(NORTHSTAR_TEMP), idx.get(NORTHSTAR_CO2)
    if not (temp_rec and co2_rec and temp_rec.get("chartable")
            and co2_rec.get("chartable")):
        return JSONResponse(
            {"available": False,
             "error": "flagship pair not present/chartable in this package"},
            status_code=503)

    # --- temperature half: every ensemble member, its own units verbatim ----
    # A member whose values contradict the manifest's declared unit is EXCLUDED
    # FROM THIS FRAME ONLY, by measurement, and NAMED in the note — never
    # rescaled, never dropped from the file/explorer/downloads. (Found at build:
    # NCEP_R1 carries ≈ −257…−261 against a declared degC_anomaly — an upstream
    # loader defect. If the pipeline fixes the member, the condition lifts and
    # it returns to the frame automatically.)
    tdf = _series_csv(NORTHSTAR_TEMP)
    tx = _x_column(tdf, NORTHSTAR_TEMP)
    tdf = tdf.sort_values(tx)
    temp_traces, excluded_members = [], []
    declared_unit = (temp_rec.get("units") or "").lower()
    for mcol in temp_rec.get("value_columns") or []:
        if mcol not in tdf.columns:
            continue
        vals = _numeric(tdf, mcol).dropna()
        if vals.empty:
            continue
        if "anomaly" in declared_unit and float(vals.abs().median()) > 10:
            excluded_members.append(
                {"measure": mcol, "median": float(vals.abs().median())})
            continue
        sub = tdf[tdf[mcol].notna()]
        temp_traces.append({
            "name": mcol, "x": _x_values(sub, tx), "y": _y_values(sub, mcol),
        })
    units_warning = None
    if excluded_members:
        names = ", ".join(e["measure"] for e in excluded_members)
        meds = ", ".join(f"{e['measure']} median |value| ≈ {e['median']:.1f}"
                          for e in excluded_members)
        units_warning = (
            f"Excluded from THIS frame (values contradict the manifest's "
            f"declared unit “{temp_rec.get('units')}”): {meds}. These members "
            f"remain unchanged in the file, the explorer and the downloads — "
            f"an upstream loader defect, reported to the Rachel pipeline, not "
            f"corrected here.")

    # --- CO2 half: GLOBAL rows first, then the measure that actually exists
    # there. (Measured at build: GLOBAL rows carry `concentration` — 567 rows —
    # and NO `concentration_deseasonalized`, which belongs to station rows.
    # Picking the measure before the group drew MLO instead of the world.)
    cdf = _series_csv(NORTHSTAR_CO2)
    cx = _x_column(cdf, NORTHSTAR_CO2)
    grp = co2_rec.get("group_column")
    cmeasures = [c for c in (co2_rec.get("value_columns") or [])
                 if c in cdf.columns]
    if not cmeasures:
        return JSONResponse(
            {"available": False,
             "error": "no CO2 measure column resolvable"}, status_code=503)
    sub_all = cdf
    co2_note = None
    if grp and grp in cdf.columns:
        is_global = sub_all[grp].astype(str).str.upper() == "GLOBAL"
        if is_global.any():
            sub_all = sub_all[is_global]
        else:  # honest fallback: name what is actually shown
            co2_note = (f"No GLOBAL rows in {grp}; showing the largest "
                        f"contributors instead.")
            means = (sub_all.assign(_v=_numeric(sub_all, cmeasures[0])).groupby(grp)["_v"]
                     .apply(lambda s: s.abs().mean()))
            keep = means.sort_values(ascending=False).head(3).index.astype(str).tolist()
            sub_all = sub_all[sub_all[grp].astype(str).isin(keep)]
    preferred, best = None, -1
    for m in ("concentration_deseasonalized", "concentration"):
        if m in cmeasures:
            n = int(sub_all[m].notna().sum())
            if n > best:
                preferred, best = m, n
    if preferred is None or best <= 0:
        preferred = cmeasures[0]
    sub = sub_all[sub_all[preferred].notna()].sort_values(cx)
    co2_traces = [{
        "name": ("CO2 — global, deseasonalized" if preferred ==
                 "concentration_deseasonalized" else "CO2 — global, monthly"),
        "x": _x_values(sub, cx), "y": _y_values(sub, preferred),
    }]

    return JSONResponse({
        "available": True,
        "temperature": {
            "sid": NORTHSTAR_TEMP, "title": temp_rec["display_name"],
            "unit": temp_rec["units"], "x_label": X_LABELS[tx],
            "start": temp_rec["first_observation"],
            "end": temp_rec["last_real_observation"],
            "traces": temp_traces,
            "excluded_members": excluded_members,
            "units_warning": units_warning,
        },
        "co2": {
            "sid": NORTHSTAR_CO2, "title": co2_rec["display_name"],
            "unit": co2_rec["units"], "x_label": X_LABELS[cx],
            "measure": preferred, "note": co2_note,
            "start": co2_rec["first_observation"],
            "end": co2_rec["last_real_observation"],
            "traces": co2_traces,
        },
    })
