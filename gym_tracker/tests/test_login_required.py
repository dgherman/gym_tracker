"""Anonymous requests must never reach user data, whatever headers they send."""
import re

import pytest

import main
from gym_tracker.tests.route_utils import all_routes

JSON = {"accept": "application/json"}

PRIVATE_ROUTES = [
    (method, re.sub(r"\{[^}]+\}", "1", route.path))
    for route in all_routes()
    if route.path not in main.PUBLIC_PATHS
    for method in sorted(route.methods - {"HEAD", "OPTIONS"})
]

# Handlers that must refuse anonymous callers even if the middleware does not.
GUARDED_PATHS = {
    "/summary", "/summary/", "/sessions/", "/purchases/", "/history",
    "/history/sessions/", "/history/purchases/",
    "/history/api/edit/session/{session_id}",
    "/history/api/edit/purchase/{purchase_id}",
    "/history/api/delete/session/{session_id}",
    "/history/api/delete/purchase/{purchase_id}",
    "/api/trainers/", "/api/categories", "/api/activities", "/api/packages/",
}


class _EverythingPublic:
    def __contains__(self, _path):
        return True


@pytest.mark.parametrize("accept", ["application/json", "text/html, application/json"])
@pytest.mark.parametrize("method,path", PRIVATE_ROUTES)
def test_anonymous_json_request_gets_401(couples, method, path, accept):
    r = couples.request(method, path, headers={"accept": accept}, follow_redirects=False)
    assert r.status_code == 401, r.text


@pytest.mark.parametrize("method,path", PRIVATE_ROUTES)
def test_anonymous_browser_request_redirects_to_login(couples, method, path):
    r = couples.request(method, path, headers={"accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == "/login"


def test_route_list_includes_routes_from_included_routers():
    assert {"/login", "/logout", "/me", "/summary"} <= {r.path for r in all_routes()}


def test_handlers_refuse_anonymous_without_middleware(couples, monkeypatch):
    monkeypatch.setattr(main, "PUBLIC_PATHS", _EverythingPublic())
    checked = set()
    for route in all_routes():
        if route.path not in GUARDED_PATHS:
            continue
        path = re.sub(r"\{[^}]+\}", "1", route.path)
        for method in route.methods:
            r = couples.request(method, path, headers=JSON, follow_redirects=False)
            assert r.status_code == 401, f"{method} {path}: {r.status_code} {r.text}"
        checked.add(route.path)
    assert checked == GUARDED_PATHS


def test_forged_host_does_not_make_private_path_public(couples):
    r = couples.get("/summary", headers={**JSON, "host": "testserver/privacy?x="})
    assert r.status_code == 401


def test_logged_in_json_request_still_works(couples, monkeypatch):
    monkeypatch.setenv("DEV_LOGIN_EMAIL", "owner@x.com")
    couples.get("/dev/login", follow_redirects=False)
    r = couples.get("/history/sessions/", headers=JSON)
    assert r.status_code == 200
    assert len(r.json()) == 1
