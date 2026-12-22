"""The API reference stays in step with the routes the server registers.

`docs/API.md` is the operator-facing map: a route that exists and is not
documented is a dead end for whoever reads the docs first. This guard reads the
decorators in `server/api.py` (the same literals the router uses) and checks each
path appears in the reference, so a new endpoint cannot land silently.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTE_RE = re.compile(r'@(?:app|router)\.(?:get|post|put|delete|patch)\(\s*"([^"]+)"')


def _routes() -> set[str]:
    source = "\n".join(
        (ROOT / "server" / name).read_text(encoding="utf-8")
        for name in ("api.py", "main.py")
    )
    return set(ROUTE_RE.findall(source))


def test_the_guard_sees_the_known_health_routes():
    # If the regex stops matching the decorators the first test would pass on an
    # empty set, so pin routes that live outside the /api prefix and one inside.
    routes = _routes()
    assert {"/health", "/health/feed", "/stats/ratios"} <= routes


def test_every_registered_route_is_in_the_api_reference():
    text = (ROOT / "docs" / "API.md").read_text(encoding="utf-8")
    missing = sorted(route for route in _routes() if route not in text)
    assert not missing, f"routes missing from docs/API.md: {missing}"
