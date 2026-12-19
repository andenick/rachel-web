"""Rachel — Climate System Observation & Emissions Response (climate.heterodata.org).

FastAPI + Jinja blueprint site on the Arcanum Site Kit, served by gunicorn with
``-k uvicorn.workers.UvicornWorker`` (a sync WSGI worker against an ASGI app
returns HTTP 500 on EVERY route, including /healthz).

Every number rendered by these routes comes from the mounted Anu web package's
own ``WEB_MANIFEST.json`` via ``app/package.py`` — never from a literal in a
template. The data root is resolved in exactly one module; see
``app/package.py``'s header for why (a sibling site defect ERW-2: HTTP 200 on every route
while the site served nothing).

ROUTE SET (SITE_SPEC page inventory): the scaffold site set plus one study
page per merged panel — ``/study/<panel-slug>`` for each of the 15 panels in
the manifest's own ``panels[]`` order. The slug is derived mechanically from
the panel name (see ``app/package.py:panel_slug``), never hand-assigned.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import chrome                       # ASK shared-chrome context processor
from app import package                      # THE data-root resolver (single source)
from app import telemetry as rachel_telemetry  # Telemetry Standard §4
from app.data_api import NORTHSTAR_CO2, NORTHSTAR_TEMP
from app.data_api import router as data_router
from app.downloads import router as downloads_router

BASE = Path(__file__).resolve().parent          # app/
PROJECT = BASE.parent                            # deploy/rachel/
STATIC = PROJECT / "static"

app = FastAPI(title="Rachel - Climate System & Emissions Response")

# Layer-3 usage events into $CARSON_TELEMETRY_DB on the rachel_telemetry named
# volume that telemetry-dash mounts read-only for /kpis. service="rachel" tags
# real traffic; our own probes are tagged "rachel-synthetic" so Uptime Kuma
# monitors and a 30 s healthcheck can never inflate it. See app/telemetry.py.
TELEMETRY_ON = rachel_telemetry.install(app)

app.include_router(data_router)
app.include_router(downloads_router)
app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")
templates = Jinja2Templates(
    directory=str(PROJECT / "templates"),
    context_processors=[chrome.ark_context],
)


def _ctx() -> dict:
    return {"meta": package.meta()}


@app.get("/", response_class=HTMLResponse)
async def landing(request: Request):
    return templates.TemplateResponse(
        request, "landing.html",
        {**_ctx(), "panels": package.panels()})


@app.get("/explore", response_class=HTMLResponse)
async def explore(request: Request):
    # default_sid is validated against the manifest (D5: a default chart on load).
    # The north-star flagship pair is rendered server-side as the featured
    # artifact; everything chartable is reachable below it.
    idx = package.series_index()
    return templates.TemplateResponse(
        request, "explore.html",
        {**_ctx(), "default_sid": package.default_series(),
         "northstar_temp": idx.get(NORTHSTAR_TEMP),
         "northstar_co2": idx.get(NORTHSTAR_CO2)})


@app.get("/study/{slug}", response_class=HTMLResponse)
async def study(request: Request, slug: str):
    """One study page per merged panel, listing exactly that panel's series.

    The panel record, its series, its row count and its QA flag all come from
    the manifest — including the Water Cycle panel's open V10 flag, which the
    SITE_SPEC requires to appear wherever that panel's series are shown.
    """
    panel = package.panel_by_slug(slug)
    if panel is None:
        raise HTTPException(404, f"unknown study panel {slug}")
    series = package.series_for_panel(panel["panel"])
    return templates.TemplateResponse(
        request, "study.html",
        {**_ctx(), "panel": panel, "panel_series": series,
         "panel_slug": package.panel_slug(panel["panel"])})


@app.get("/data", response_class=HTMLResponse)
async def data(request: Request):
    return templates.TemplateResponse(request, "data.html", _ctx())


@app.get("/code", response_class=HTMLResponse)
async def code(request: Request):
    return templates.TemplateResponse(request, "code.html", _ctx())


@app.get("/methodology", response_class=HTMLResponse)
async def methodology(request: Request):
    return templates.TemplateResponse(
        request, "methodology.html",
        {**_ctx(), "panels": package.panels(),
         "excluded_panels": package.excluded_panels()})


@app.get("/about", response_class=HTMLResponse)
async def about(request: Request):
    return templates.TemplateResponse(
        request, "about.html",
        {**_ctx(), "panels": package.panels()})


@app.get("/healthz", response_class=PlainTextResponse)
async def healthz():
    """Liveness AND data-mount readiness.

    A 200 that only proves the process is up is what let a sibling site look healthy while
    serving an empty catalogue. This reports the mount state and the series count
    in the body, so a smoke test can assert a COUNT rather than a status code.
    """
    m = package.meta()
    if not m.get("available"):
        return PlainTextResponse("degraded package=unmounted series=0", status_code=503)
    c = m["counts"]
    return (f"ok package=mounted series={c['series_published']} "
            f"csv={c['chopped_csv']} parquet={c['chopped_parquet']} "
            f"xlsx={c['chopped_xlsx']} chartable={c['series_chartable']}")


@app.post("/__track", response_class=PlainTextResponse, status_code=204)
async def track():
    """First-party click beacon target for ark-track.js / ark-triad.js.

    It intentionally does nothing beyond returning 204: the Layer-3 middleware
    already records one ``usage_events`` row for THIS request, so a triad click
    is counted once, under service="rachel", with no second store to reconcile.
    The endpoint exists so the beacon does not 404 — a beacon firing into a 404
    is indistinguishable, in the logs, from a beacon that is not firing at all.
    """
    return PlainTextResponse("", status_code=204)


@app.get("/llms.txt", response_class=PlainTextResponse)
async def llms_txt():
    p = package.LLMS_TXT
    return p.read_text(encoding="utf-8") if p.is_file() else ""
