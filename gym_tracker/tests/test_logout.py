"""Logging out must leave the user signed out, not bounce through Google."""
import pytest
from starlette.responses import RedirectResponse

from gym_tracker import auth

HTML = {"accept": "text/html"}


def test_logout_ends_on_signed_out_page(couples, monkeypatch):
    monkeypatch.setenv("DEV_LOGIN_EMAIL", "owner@x.com")
    couples.get("/dev/login", follow_redirects=False)
    assert couples.get("/", headers=HTML, follow_redirects=False).status_code == 200

    r = couples.get("/logout", headers=HTML)  # follows redirects like a browser

    assert r.status_code == 200
    assert r.url.path == "/signed-out"
    assert "You are signed out" in r.text
    assert "/login" not in [h.url.path for h in r.history]
    r = couples.get("/", headers=HTML, follow_redirects=False)
    assert r.headers["location"] == "/login"


@pytest.mark.parametrize("url,expected", [
    ("/login", {}),
    ("/login?choose_account=1", {"prompt": "select_account"}),
])
def test_login_asks_for_account_only_when_requested(couples, monkeypatch, url, expected):
    seen = {}

    async def fake_redirect(request, redirect_uri, **kwargs):
        seen.update(kwargs)
        return RedirectResponse("https://accounts.google.com/")

    monkeypatch.setattr(auth.oauth.google, "authorize_redirect", fake_redirect)
    couples.get(url, follow_redirects=False)
    assert seen == expected
