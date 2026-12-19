"""app/chrome.py — Arcanum Site Kit (ASK) context processor for Rachel.

Injects the shared-chrome template vars (site_key, site_title, site_home,
hub_url, author_url, nav, ecosystem, cdf, dpr_url) into every Jinja2
TemplateResponse, so the vendored header / action-footer partials and the
server-rendered Research Triad render with no per-route wiring.

NOTE — a sibling site's copy of this file resolved the ecosystem manifest as
``Path(__file__).parent / "static" / "_shared" / "ecosystem.json"``, i.e. under
``app/static/``, which does not exist (the static tree is a sibling of ``app/``).
Its loader therefore always fell into the except branch and every page rendered
with an EMPTY ecosystem. The path is correct here (sibling static tree) and is
asserted by ``tests/test_structure.py`` so it cannot regress silently.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

BASE = Path(__file__).resolve().parent          # app/
PROJECT = BASE.parent                            # deploy/rachel/
ECO_PATH = PROJECT / "static" / "_shared" / "ecosystem.json"

SITE_KEY = "rachel"
SITE_TITLE = "Rachel"

# Descriptive canonical host (SITE_SPEC: climate.heterodata.org). The site KEEPS
# its codename branding ("Rachel") — only the URL is descriptive. The estate
# pattern (ESTATE_PAIRING_HYPERPLAN) is a codename host 301 at the edge;
# rachel is NOT YET ROUTED (see docker-compose.yml header), so this constant is
# the address the site will declare as canonical once the tunnel rule exists.
# It matches the package's own ``domain`` field.
CANONICAL_BASE = "https://climate.heterodata.org"

NAV = [
    {"label": "Explore", "href": "/explore"},
    {"label": "Studies", "href": "/#panels"},
    {"label": "Data", "href": "/data"},
    {"label": "Code", "href": "/code"},
    {"label": "Methodology", "href": "/methodology"},
    {"label": "About", "href": "/about"},
]


@lru_cache(maxsize=1)
def _load_ecosystem() -> dict:
    try:
        return json.loads(ECO_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"sites": [], "anchors": {}}


def site_entry() -> dict:
    for s in _load_ecosystem().get("sites", []):
        if s.get("key") == SITE_KEY:
            return s
    return {}


def ark_context(request):
    """Jinja2 context processor — vars for the ASK header/footer/triad partials."""
    path = request.url.path
    nav = []
    for n in NAV:
        href = n["href"]
        # "/#panels" targets the landing's panel directory; active only there.
        active = (path == "/" if href == "/#panels"
                  else path.startswith(href if href != "/" else "\0"))
        nav.append({**n, "active": active})
    entry = site_entry()
    return {
        "site_key": SITE_KEY,
        "site_title": SITE_TITLE,
        "site_home": "/",
        "hub_url": "https://heterodata.org",
        "author_url": "https://nickanderson.us",
        "nav": nav,
        "ecosystem": _load_ecosystem(),
        # The server-rendered Research Triad (adapters/jinja_triad.html.j2) reads
        # this. Passing it from the site's OWN ecosystem entry means the triad's
        # hrefs, formats and size label all come from one manifest.
        "cdf": entry.get("cdf"),
        "dpr_url": "/methodology",
        "disclaimer_source": "the publisher named for each series in PROVENANCE.csv",
        # Absolute canonical address of THIS page. Built from the request path so
        # every route declares its own canonical, and from CANONICAL_BASE (never
        # request.url) so a request arriving on any host still names the
        # descriptive host as canonical.
        "canonical_url": CANONICAL_BASE + path,
    }
