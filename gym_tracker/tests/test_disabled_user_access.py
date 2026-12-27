"""A session stops working as soon as its user is no longer active."""
import re

import pytest
from fastapi.routing import APIRoute

import main
from gym_tracker import models
from gym_tracker.tests.db_test_utils import TestSessionLocal
from gym_tracker.tests.route_utils import all_routes

JSON = {"accept": "application/json"}
HTML = {"accept": "text/html"}

PRIVATE_ROUTES = [
    (method, re.sub(r"\{[^}]+\}", "1", route.path))
    for route in all_routes()
    if isinstance(route.original_route, APIRoute) and route.path not in main.PUBLIC_PATHS
    for method in sorted(route.methods)
]


def _set_user(user_id, **values):
    db = TestSessionLocal()
    try:
        db.query(models.User).filter(models.User.id == user_id).update(values)
        db.commit()
    finally:
        db.close()


@pytest.fixture
def owner(couples, monkeypatch):
    monkeypatch.setenv("DEV_LOGIN_EMAIL", "owner@x.com")
    couples.get("/dev/login", follow_redirects=False)
    assert couples.get("/history/sessions/", headers=JSON).status_code == 200
    return couples


@pytest.mark.parametrize("method,path", PRIVATE_ROUTES)
def test_disabled_user_is_refused_everywhere(owner, method, path):
    _set_user(owner._ids["owner"], status="disabled", is_active=False)
    r = owner.request(method, path, headers=JSON, follow_redirects=False)
    assert r.status_code == 401, r.text


@pytest.mark.parametrize("status", ["pending", "disabled", "", "Active "])
def test_any_non_active_status_is_refused(owner, status):
    _set_user(owner._ids["owner"], status=status)
    assert owner.get("/summary", headers=JSON).status_code == 401


def test_disabled_admin_loses_admin_access(owner):
    _set_user(owner._ids["owner"], role="admin")
    assert owner.get("/admin/clients", headers=HTML).status_code == 200
    _set_user(owner._ids["owner"], status="disabled", is_active=False)
    r = owner.get("/admin/clients", headers=HTML, follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == "/login"


def test_deleted_user_is_refused(owner):
    _set_user(owner._ids["owner"], id=9999)
    assert owner.get("/summary", headers=JSON).status_code == 401


def test_refusal_drops_the_login_cookie(owner):
    _set_user(owner._ids["owner"], status="disabled")
    owner.get("/history", headers=HTML, follow_redirects=False)
    assert main.settings.SESSION_COOKIE_NAME not in owner.cookies


def test_public_pages_still_load_for_disabled_user(owner):
    _set_user(owner._ids["owner"], status="disabled")
    assert owner.get("/privacy", headers=HTML).status_code == 200


def test_other_users_are_unaffected(owner):
    _set_user(owner._ids["partner"], status="disabled")
    assert owner.get("/summary", headers=JSON).status_code == 200
