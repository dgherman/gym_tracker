"""Behind HTTPS the session cookie is Secure and HSTS is sent; local HTTP is unchanged.

Both are decided when main.py is imported, so each case runs in its own process.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

SCRIPT = """
import base64, json, sys
from itsdangerous import TimestampSigner
from fastapi.testclient import TestClient
import main
from gym_tracker import models
from gym_tracker.database import Base, SessionLocal, engine

Base.metadata.create_all(bind=engine)
db = SessionLocal()
user = models.User(google_sub="s", email="u@x.com", role="client", status="active")
db.add(user)
db.commit()

base = sys.argv[1]
signer = TimestampSigner(main.settings.SESSION_SECRET)
data = base64.b64encode(json.dumps({"user_id": user.id}).encode())
cookie = {"cookie": f"{main.settings.SESSION_COOKIE_NAME}={signer.sign(data).decode()}"}
client = TestClient(main.app, base_url=base, follow_redirects=False)
out = {}
for name, path, extra in [
    ("public", "/healthz", {}),
    ("refused", "/history", {}),
    ("logged_in", "/history", cookie),
    ("logout", "/logout", cookie),
]:
    r = client.get(path, headers={"accept": "text/html", **extra})
    out[name] = {
        "status": r.status_code,
        "hsts": r.headers.get("strict-transport-security"),
        "cookie": (r.headers.get("set-cookie") or "").lower(),
    }
print(json.dumps(out))
"""


def _run(base_url, tmp_path, secret="s" * 32):
    env = {
        **os.environ,
        "BASE_URL": base_url,
        "SESSION_SECRET": secret,
        "SQLALCHEMY_DATABASE_URL": f"sqlite:///{tmp_path / 'https.db'}",
    }
    return subprocess.run(
        [sys.executable, "-c", SCRIPT, base_url],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=60,
    )


def _responses(base_url, tmp_path):
    p = _run(base_url, tmp_path)
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout.splitlines()[-1])
    assert [r["status"] for r in out.values()] == [200, 307, 200, 307]
    # Every logged-in response renews the 14-day cookie, so active users stay
    # logged in. Logout must clear it, not renew it.
    assert "max-age=1209600" in out["logged_in"]["cookie"]
    assert "=null;" in out["logout"]["cookie"]
    return out


@pytest.mark.parametrize("base_url", ["https://gym.example", "HTTPS://gym.example/"])
def test_https_sets_secure_cookie_and_hsts(base_url, tmp_path):
    out = _responses(base_url, tmp_path)
    assert {r["hsts"] for r in out.values()} == {"max-age=86400"}
    assert "; secure" in out["logged_in"]["cookie"]
    assert "; secure" in out["logout"]["cookie"]


def test_plain_http_has_neither(tmp_path):
    out = _responses("http://localhost:8000", tmp_path)
    assert {r["hsts"] for r in out.values()} == {None}
    assert "; secure" not in out["logged_in"]["cookie"]


@pytest.mark.parametrize("secret", ["", "change-me-please", "s" * 31])
def test_https_refuses_to_start_with_a_weak_secret(secret, tmp_path):
    p = _run("https://gym.example", tmp_path, secret)
    assert p.returncode != 0
    assert "SESSION_SECRET must be set" in p.stderr


def test_plain_http_starts_with_the_default_secret(tmp_path):
    assert _run("http://localhost:8000", tmp_path, "change-me-please").returncode == 0
