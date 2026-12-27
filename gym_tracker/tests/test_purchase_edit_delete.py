"""Deleting or editing a purchase must not cause server errors or bad rows."""
from datetime import datetime

import pytest

from gym_tracker import models
from gym_tracker.tests.db_test_utils import TestSessionLocal

JSON = {"accept": "application/json"}


@pytest.fixture
def owner(couples, monkeypatch):
    monkeypatch.setenv("DEV_LOGIN_EMAIL", "owner@x.com")
    couples.get("/dev/login", follow_redirects=False)
    return couples


def _purchase(pid):
    db = TestSessionLocal()
    try:
        p = db.get(models.Purchase, pid)
        return p and (p.total_sessions, p.sessions_remaining, p.purchase_date)
    finally:
        db.close()


def _set(pid, **values):
    db = TestSessionLocal()
    try:
        db.query(models.Purchase).filter(models.Purchase.id == pid).update(values)
        db.commit()
    finally:
        db.close()


def test_delete_purchase_with_sessions_is_refused(owner):
    pid, sid = owner._ids["purchase"], owner._ids["session"]
    r = owner.post(f"/history/api/delete/purchase/{pid}", headers=JSON)
    assert r.status_code == 409
    assert "1 logged session" in r.json()["detail"]
    assert _purchase(pid) is not None
    assert [s["id"] for s in owner.get("/history/sessions/", headers=JSON).json()] == [sid]


def test_delete_purchase_after_its_sessions_works(owner):
    pid, sid = owner._ids["purchase"], owner._ids["session"]
    assert owner.post(f"/history/api/delete/session/{sid}", headers=JSON).status_code == 200
    assert owner.post(f"/history/api/delete/purchase/{pid}", headers=JSON).status_code == 200
    assert _purchase(pid) is None


@pytest.mark.parametrize("change", [
    {"sessions_remaining": None},
    {"total_sessions": None},
    {"purchase_date": None},
    {"sessions_remaining": -1},
    {"sessions_remaining": 11},
    {"total_sessions": 5},
    {"sessions_remaining": "many"},
    {"purchase_date": "nope"},
])
def test_invalid_purchase_edit_is_rejected(owner, change):
    pid = owner._ids["purchase"]
    before = _purchase(pid)
    r = owner.post(f"/history/api/edit/purchase/{pid}", json=change, headers=JSON)
    assert r.status_code == 422, r.text
    assert _purchase(pid) == before


def test_purchase_edit_keeps_omitted_fields(owner):
    pid = owner._ids["purchase"]
    r = owner.post(
        f"/history/api/edit/purchase/{pid}",
        json={"purchase_date": "2026-05-02T10:00:00"}, headers=JSON,
    )
    assert r.status_code == 200
    total, remaining, date = _purchase(pid)
    assert (total, remaining, date.isoformat()) == (10, 10, "2026-05-02T10:00:00")


def test_purchase_with_empty_counts_does_not_break_pages(owner):
    pid, sid = owner._ids["purchase"], owner._ids["session"]
    _set(pid, purchase_date=datetime(2026, 5, 1),
         sessions_remaining=None, total_sessions=None)
    assert owner.get("/summary", headers=JSON).json()[0]["remaining"] == 0
    row = owner.get("/history/purchases/", headers=JSON).json()[0]
    assert (row["total_sessions"], row["sessions_remaining"]) == (0, 0)
    assert owner.get("/history", headers={"accept": "text/html"}).status_code == 200
    assert owner.post(f"/history/api/delete/session/{sid}", headers=JSON).status_code == 200
    assert _purchase(pid)[1] == 1
