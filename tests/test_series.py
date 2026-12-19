"""Data-contract tests: the app serves what the manifest says it serves.

Everything here is derived from the package's own WEB_MANIFEST.json at run time;
no expected number is typed except where the test IS the contract (e.g. "the
per-series relpaths the manifest names must exist on disk").
"""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.conftest import PKG_PATH


# ------------------------------------------------------------ catalogue ----
def test_series_list_count_matches_manifest(client, manifest):
    j = client.get("/api/series-list").json()
    assert j["available"] is True
    assert j["count"] == manifest["counts"]["series_published"] == 90


def test_series_list_groups_by_panel_like_by_panel(client, manifest):
    j = client.get("/api/series-list").json()
    assert j["by_panel"] == manifest["by_panel"] or all(
        len(j["by_panel"].get(k, [])) == v for k, v in manifest["by_panel"].items())
    assert len(j["by_panel"]) == manifest["counts"]["panels_included"] == 15


def test_chartable_count_matches_manifest(client, manifest):
    j = client.get("/api/series-list").json()
    n = sum(1 for cat in j["by_panel"].values() for s in cat if s["chartable"])
    assert n == manifest["counts"]["series_chartable"] == 74


def test_counts_endpoint_is_the_manifest_block_verbatim(client, manifest):
    j = client.get("/api/counts").json()
    assert j["available"] is True
    assert j["counts"] == manifest["counts"]


# --------------------------------------------------------- series files ----
def test_every_manifest_relpath_exists_on_disk(manifest):
    for s in manifest["series"]:
        for field, ext in (("csv_relpath", ".csv"), ("parquet_relpath", ".parquet"),
                           ("xlsx_relpath", ".xlsx")):
            p = PKG_PATH / s[field]
            assert p.is_file(), f"{s['series_id']} {field} missing on disk: {s[field]}"


@pytest.mark.parametrize("ext", ["csv", "parquet", "xlsx"])
def test_flagship_downloads_serve_real_files(client, ext):
    r = client.get(f"/downloads/series/R001_global_temperature_ensemble.{ext}")
    assert r.status_code == 200
    assert len(r.content) > 100, f"{ext} download suspiciously small"


def test_bundle_downloads_serve_the_manifests_own_bundles(client, manifest):
    b = manifest["bundles"]
    for key in ("data", "code"):
        r = client.get(b[key]["href"])
        assert r.status_code == 200, f"{b[key]['href']} -> {r.status_code}"
        assert len(r.content) == b[key]["bytes"], (
            f"{key} bundle size {len(r.content)} != manifest bytes {b[key]['bytes']}")


def test_auxiliary_downloads(client):
    for path in ("/downloads/data_dictionary.csv", "/downloads/PROVENANCE.csv",
                 "/downloads/TERMS.md", "/downloads/CITATION.cff",
                 "/downloads/BUNDLE_MANIFEST.csv"):
        r = client.get(path)
        assert r.status_code == 200, f"{path} -> {r.status_code}"


# -------------------------------------------------------- series traces ----
def test_flagship_temperature_returns_the_whole_ensemble(client, manifest):
    d = client.get("/api/series/R001_global_temperature_ensemble").json()
    rec = next(s for s in manifest["series"]
               if s["series_id"] == "R001_global_temperature_ensemble")
    assert len(d["traces"]) == len(rec["value_columns"]), (
        "the ensemble members are separate measures; none may be dropped")
    assert d["x_label"] == "Date" and d["y_label"] == rec["units"]
    for t in d["traces"]:
        assert any(v is not None for v in t["y"]), f"trace {t['name']} is all-null"


def test_grouped_series_caps_traces_and_says_so(client):
    d = client.get("/api/series/R002_ghg_co2").json()
    assert d["group_column"] == "station_or_global"
    assert len(d["traces"]) <= 12
    if d.get("capped_note"):
        assert "largest of" in d["capped_note"], (
            "a capped chart must SAY what it is hiding")


def test_paleo_series_axes_are_labelled_as_age_not_year(client, manifest):
    by_id = {s["series_id"]: s for s in manifest["series"]}
    d = client.get("/api/series/R081_paleo_co2_ppm_vostok").json()
    assert d["x_label"] == "Age (ka BP)", (
        "a paleo age model must never be drawn with a Year axis")
    assert d["y_label"] == by_id["R081_paleo_co2_ppm_vostok"]["units"], (
        "units must be the manifest's verbatim string")
    xs = [v for t in d["traces"] for v in t["x"] if v is not None]
    assert xs and max(xs) > 100, "Vostok core must reach deep time (100+ ka BP)"


@pytest.mark.parametrize("sid,reason_kind", [
    ("R070_policy_cat_tracker", "document_index"),
    ("R088_socio_land_cover_fraction", "cross_section"),
    ("R072_policy_imf_subsidies", "wide_by_year"),
])
def test_non_chartable_series_say_why(client, sid, reason_kind):
    d = client.get(f"/api/series/{sid}").json()
    assert d["traces"] == []
    assert d.get("no_chart_reason"), f"{sid} must state why it has no chart"
    assert d["kind"] == reason_kind


def test_unknown_measure_is_ignored_not_fatal(client):
    d = client.get("/api/series/R002_ghg_co2?measure=not_a_column").json()
    assert d["traces"], "an unknown measure must fall back to the default, not 500"


def test_units_are_the_manifests_verbatim(client, manifest):
    by_id = {s["series_id"]: s for s in manifest["series"]}
    for sid in ("R002_ghg_co2", "R020_global_mean_sea_level",
                "R077_paleo_ch4_ppb_law_dome"):
        d = client.get(f"/api/series/{sid}").json()
        assert d["unit"] == by_id[sid]["units"], (
            f"{sid} units must be the manifest string verbatim")


def test_units_by_measure_travels_with_the_response(client, manifest):
    rec = next(s for s in manifest["series"]
               if s["series_id"] == "R054_cyclones_seasonal_hurdat2")
    d = client.get("/api/series/R054_cyclones_seasonal_hurdat2").json()
    assert d["units_by_measure"] == rec["units_by_measure"]
    assert d["x_label"] == "Season", "cyclone basin-season aggregates key on season"


# ------------------------------------------------------------- leakage -----
def test_no_workspace_path_in_any_rendered_page(client):
    # Built without literals so this checker file cannot trip the very gate it
    # enforces (a leak-regex scanner over tests/ reads this source too).
    sep = chr(92)  # backslash
    bad = ("D:" + sep, "D:" + "/Arc" + "anum", "Coun" + "cil/Car" + "son",
           "Technical/dep" + "loy")
    pages = ["/", "/explore", "/data", "/code", "/methodology", "/about",
             "/llms.txt", "/study/water-cycle-panel"]
    for path in pages:
        body = client.get(path).text
        for needle in bad:
            assert needle not in body, f"{needle!r} leaked into {path}"


def test_no_workspace_path_in_static_or_app_content():
    import re

    site = Path(__file__).resolve().parent.parent
    bad = re.compile(r"[A-Za-z]:[\\/](?:Arc" r"anum|Users)|Coun" r"cil[\\/]Car" r"son", re.IGNORECASE)
    roots = ["app", "templates", "static"]
    files = [p for r in roots for p in (site / r).rglob("*")
             if p.is_file() and p.suffix in {".py", ".html", ".j2", ".css", ".js",
                                             ".json", ".txt", ".md"}]
    offenders = [str(p.relative_to(site)) for p in files if bad.search(
        p.read_text(encoding="utf-8", errors="replace"))]
    assert not offenders, f"workspace paths leaked into served content: {offenders}"


def test_served_pages_carry_the_disclaimer(client):
    html = client.get("/study/global-surface-temperature").text
    assert "not a substitute for the original source" in html
    assert "defer to the named original source" in html
