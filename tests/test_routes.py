"""Route-level behaviour against the REAL mounted package.

The healthz contract here is EXACT: the body is compared for string equality
against the counts block of the package's own WEB_MANIFEST.json. A 200 that
only proves the process is up is the estate's named failure mode (a sibling site ERW-2);
these tests fail on it.
"""
from __future__ import annotations

import importlib

import pytest

from tests.conftest import MANIFEST


def _slug(panel_name: str) -> str:
    import re
    import unicodedata

    text = unicodedata.normalize("NFKD", panel_name).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return re.sub(r"-{2,}", "-", text)


def _panel_slugs(manifest: dict) -> list[str]:
    published = [p for p in manifest["panels"]
                 if p.get("bucket") in ("included", "included_with_qa_flag")]
    return [_slug(p["panel"]) for p in published]


# ---------------------------------------------------------------- healthz --
def test_healthz_body_is_exactly_the_manifest_counts(client, manifest):
    c = manifest["counts"]
    expected = (f"ok package=mounted series={c['series_published']} "
                f"csv={c['chopped_csv']} parquet={c['chopped_parquet']} "
                f"xlsx={c['chopped_xlsx']} chartable={c['series_chartable']}")
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.text == expected, (
        f"healthz body must equal the manifest counts exactly.\n"
        f"  observed: {r.text!r}\n  expected: {expected!r}"
    )


def test_healthz_known_shape_for_the_rachel_package(client, manifest):
    """The accepted deployment body (SITE_SPEC acceptance, counts from the
    manifest — asserted against the manifest again, not typed from memory)."""
    c = manifest["counts"]
    assert (c["series_published"], c["chopped_csv"], c["chopped_parquet"],
            c["chopped_xlsx"], c["series_chartable"]) == (90, 90, 90, 90, 74)
    assert client.get("/healthz").text == (
        "ok package=mounted series=90 csv=90 parquet=90 xlsx=90 chartable=74")


def test_healthz_503_when_the_package_is_missing(tmp_path):
    """Fail-loud: an unmounted/empty package must 503, never a bare 200."""
    import os

    from fastapi.testclient import TestClient

    real = os.environ["RACHEL_DATA_DIR"]
    os.environ["RACHEL_DATA_DIR"] = str(tmp_path / "no_such_package")
    try:
        import app.package as pkg_mod

        importlib.reload(pkg_mod)  # rebind PKG to the missing dir
        from app.main import app  # same module object; reads pkg_mod at call time

        r = TestClient(app).get("/healthz")
        assert r.status_code == 503
        assert "degraded" in r.text and "package=unmounted" in r.text
    finally:
        os.environ["RACHEL_DATA_DIR"] = real
        importlib.reload(pkg_mod)  # restore the real resolver for other tests


# ------------------------------------------------------------------ routes --
@pytest.mark.parametrize("path", [
    "/", "/explore", "/data", "/code", "/methodology", "/about",
    "/llms.txt", "/api/counts", "/api/series-list", "/api/northstar",
])
def test_core_routes_return_200(client, path):
    r = client.get(path)
    assert r.status_code == 200, f"{path} returned {r.status_code}"


def test_llms_txt_is_the_package_one(client, manifest):
    r = client.get("/llms.txt")
    assert "Rachel" in r.text
    assert str(manifest["counts"]["series_published"]) in r.text


def test_track_beacon_returns_204(client):
    r = client.post("/__track")
    assert r.status_code == 204


def test_unknown_series_404s(client):
    assert client.get("/api/series/R999_does_not_exist").status_code == 404


# ------------------------------------------------------------- study pages --
def test_every_panel_has_a_study_page(client, manifest):
    published = [p for p in manifest["panels"]
                 if p.get("bucket") in ("included", "included_with_qa_flag")]
    assert len(published) == manifest["counts"]["panels_included"] == 15
    for slug in _panel_slugs(manifest):
        r = client.get(f"/study/{slug}")
        assert r.status_code == 200, f"/study/{slug} returned {r.status_code}"


def test_study_slugs_are_unique_and_clean(client, manifest):
    slugs = _panel_slugs(manifest)
    assert len(set(slugs)) == len(slugs), f"slug collision in {slugs}"
    for s in slugs:
        assert s == s.lower() and " " not in s and "+" not in s


def _panel_list():
    import json

    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    published = [p for p in m["panels"]
                 if p.get("bucket") in ("included", "included_with_qa_flag")]
    assert len(published) == m["counts"]["panels_included"] == 15
    return [(p["panel"], _slug(p["panel"])) for p in published]


@pytest.mark.parametrize("panel,slug", _panel_list())
def test_study_page_lists_only_its_own_panels_series(client, manifest, panel, slug):
    """Each study page shows exactly its panel's series — every one of them,
    and no series from any other panel."""
    r = client.get(f"/study/{slug}")
    assert r.status_code == 200
    html = r.text
    own = [s["series_id"] for s in manifest["series"] if s["panel"] == panel]
    others = [s["series_id"] for s in manifest["series"] if s["panel"] != panel]
    assert own, f"panel {panel} has no series in the manifest"
    for sid in own:
        assert sid in html, f"{sid} missing from /study/{slug}"
    for sid in others:
        assert sid not in html, f"{sid} (panel mismatch) leaked onto /study/{slug}"
    # The page names its panel and its QA state travels with it.
    assert panel in html
    rec = next(p for p in manifest["panels"] if p["panel"] == panel)
    if rec.get("qa_flag"):
        assert rec["qa_flag"] in html, (
            f"{panel} carries QA flag {rec['qa_flag']!r} — it must be displayed")


def test_water_cycle_study_page_shows_its_qa_flag(client, manifest):
    """SITE_SPEC acceptance: the Water Cycle QA flag appears wherever its
    series appear. The flag text is read from the manifest, never typed."""
    rec = next(p for p in manifest["panels"] if "Water Cycle" in p["panel"])
    assert rec.get("qa_flag"), "expected the Water Cycle panel to carry a QA flag"
    slug = _slug(rec["panel"])
    for path in (f"/study/{slug}", "/methodology", "/"):
        html = client.get(path).text
        assert rec["qa_flag"] in html, f"QA flag missing from {path}"


def test_unknown_study_slug_404s(client):
    assert client.get("/study/no-such-panel").status_code == 404


def test_excluded_study_buckets_have_no_pages(client, manifest):
    """Scope enforcement: the manifest's excluded_with_evidence buckets (the
    pending ozone / aerosols / facility-level studies) are OFF the site."""
    excluded = [p for p in manifest["panels"]
                if p.get("bucket") == "excluded_with_evidence"]
    assert len(excluded) >= 3, "expected the pending studies to be listed as excluded"
    for p in excluded:
        slug = _slug(p["panel"])
        assert client.get(f"/study/{slug}").status_code == 404, (
            f"{p['panel']} is out of scope — it must not have a study page")
        # ...but the methodology page names it honestly as excluded.
        assert p["panel"] in client.get("/methodology").text


# ------------------------------------------------------------ north-star ----
def test_explore_renders_both_flagship_series(client, manifest):
    """The north-star artifact cites BOTH flagship series server-side."""
    html = client.get("/explore").text
    by_id = {s["series_id"]: s for s in manifest["series"]}
    for sid in ("R001_global_temperature_ensemble", "R002_ghg_co2"):
        assert sid in html, f"flagship {sid} not cited on /explore"
        assert by_id[sid]["display_name"] in html


def test_northstar_api_returns_both_halves(client, manifest):
    j = client.get("/api/northstar").json()
    assert j["available"] is True
    by_id = {s["series_id"]: s for s in manifest["series"]}
    assert j["temperature"]["unit"] == by_id["R001_global_temperature_ensemble"]["units"]
    assert j["co2"]["unit"] == by_id["R002_ghg_co2"]["units"]
    assert len(j["temperature"]["traces"]) >= 5, "expected the multi-product ensemble"
    assert len(j["co2"]["traces"]) == 1
    co2_y = [v for v in j["co2"]["traces"][0]["y"] if v is not None]
    assert co2_y and 300 < max(co2_y) < 500, (
        f"CO2 ppm out of physical range: max {max(co2_y) if co2_y else None}")
    temp_y = [v for t in j["temperature"]["traces"] for v in t["y"] if v is not None]
    # ±3 degC monthly anomaly bound: real products (CRUTEM5 land-only) reach
    # −2.21; only the excluded Kelvin-scale member would break this.
    assert temp_y and -3 < min(temp_y) < 3, (
        f"degC anomaly out of physical range: min {min(temp_y)}")
    assert not j["co2"].get("note"), (
        f"the CO2 half must draw the GLOBAL rows, not a fallback: {j['co2']['note']}")


def test_northstar_excludes_only_unit_contradicting_members_and_says_so(client, manifest):
    """R001's NCEP_R1 member carries ≈ −257…−261 against a declared
    degC_anomaly (measured package defect). The frame must (a) keep it out of
    the y-mix BY MEASUREMENT, (b) NAME it in a warning, and (c) leave it in the
    plain /api/series view and the downloads, unchanged."""
    j = client.get("/api/northstar").json()
    excluded = {e["measure"] for e in j["temperature"]["excluded_members"]}
    drawn = {t["name"] for t in j["temperature"]["traces"]}
    rec = next(s for s in manifest["series"]
               if s["series_id"] == "R001_global_temperature_ensemble")
    members = set(rec["value_columns"])
    assert drawn | excluded == members, "every member must be drawn or excluded"
    assert not (drawn & excluded)
    assert "NCEP_R1" in excluded, "the measured unit-contradicting member must be caught"
    assert "NCEP_R1" in j["temperature"]["units_warning"]
    assert "degC_anomaly" in j["temperature"]["units_warning"]
    # (c) the plain series endpoint and the downloads keep ALL members, as-is.
    d = client.get("/api/series/R001_global_temperature_ensemble").json()
    plain = {t["name"] for t in d["traces"]}
    assert plain == members, "the explorer view must NOT drop the defective member"
    assert any(v is not None and v < -200 for t in d["traces"] if t["name"] == "NCEP_R1"
               for v in t["y"]), "NCEP_R1 must be served unchanged, never rescaled"
