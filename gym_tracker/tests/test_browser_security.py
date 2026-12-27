"""Saved text must not run as code in a browser, and the CSP must back that up."""
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

from gym_tracker import models
from gym_tracker.tests.db_test_utils import TestSessionLocal

HTML = {"accept": "text/html"}
TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
PAGES = [
    "/", "/history", "/reports", "/privacy", "/terms", "/signed-out",
    "/admin", "/admin/trainers", "/admin/packages", "/admin/activities", "/admin/clients",
]
NASTY = """x');alert(1)//"><img src=x onerror=alert(2)>"""


class _Tags(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


@pytest.fixture
def admin(couples, monkeypatch):
    db = TestSessionLocal()
    db.query(models.User).filter(models.User.email == "owner@x.com").update(
        {"role": "admin", "full_name": NASTY}
    )
    db.add(models.Trainer(name=NASTY))
    db.add(models.Package(name=NASTY, duration_minutes=30, total_sessions=10, price_per_session=1))
    db.commit()
    db.close()
    monkeypatch.setenv("DEV_LOGIN_EMAIL", "owner@x.com")
    couples.get("/dev/login", follow_redirects=False)
    return couples


@pytest.mark.parametrize("path", PAGES)
def test_page_only_has_scripts_the_policy_allows(admin, path):
    r = admin.get(path, headers=HTML)
    assert r.status_code == 200
    csp = r.headers["content-security-policy"]
    nonce = re.search(r"script-src 'nonce-([^']+)'", csp).group(1)
    assert r.headers["x-content-type-options"] == "nosniff"
    for tag, attrs in _Tags(r.text).tags:
        assert not [a for a in attrs if a.startswith("on")], (tag, attrs)
        assert attrs.get("src") != "x"  # the payload's <img> must stay text
        if tag == "script":
            assert attrs.get("nonce") == nonce
        if "cdn.jsdelivr.net" in (attrs.get("src") or attrs.get("href") or ""):
            assert attrs["integrity"].startswith("sha384-")
            assert attrs["crossorigin"] == "anonymous"


def test_nonce_changes_on_every_response(couples):
    seen = {couples.get("/privacy").headers["content-security-policy"] for _ in range(3)}
    assert len(seen) == 3


def test_refusals_carry_the_policy(couples):
    r = couples.get("/history", headers=HTML, follow_redirects=False)
    assert r.status_code == 307
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


@pytest.mark.parametrize("path", sorted(TEMPLATES.rglob("*.html")), ids=lambda p: p.name)
def test_templates_have_no_inline_handlers(path):
    # Also covers markup that page scripts build as strings.
    text = re.sub(r"\{#.*?#\}", "", path.read_text(), flags=re.S)
    assert not re.findall(r"""\son[a-z]+=["']""", text)
    # Names inserted into HTML strings must go through escapeHtml.
    assert not re.findall(r"\$\{[\w.]*\.(?:name|label|unit|key|detail|notes|trainer)\}", text)
