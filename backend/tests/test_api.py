import os
import tempfile

os.environ["RD_DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db").replace("\\", "/")

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import DEMO_EMAIL, DEMO_PASSWORD

VIEWS = ["meta", "today", "calendar", "pace", "compset", "channels", "leak", "group", "reputation", "ota", "reports"]
REPORTS = ["flash", "pickup", "pace", "owner", "cancel", "index", "ratelog", "schedule"]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def auth(c, email=DEMO_EMAIL, pw=DEMO_PASSWORD):
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_login_required(client):
    assert client.get("/api/hotels").status_code == 401
    assert client.post("/api/auth/login", json={"email": DEMO_EMAIL, "password": "nope1234"}).status_code == 401


def test_every_screen_and_report(client):
    h = auth(client)
    hotels = client.get("/api/hotels", headers=h).json()
    assert len(hotels) == 3
    assert client.get("/api/portfolio", headers=h).status_code == 200
    for ho in hotels:
        for v in VIEWS:
            r = client.get(f"/api/hotels/{ho['id']}/{v}", headers=h)
            assert r.status_code == 200, (ho["name"], v, r.text)
        for rep in REPORTS:
            r = client.get(f"/api/hotels/{ho['id']}/reports/{rep}", headers=h)
            assert r.status_code == 200, (ho["name"], rep, r.text)
            assert r.json()["sections"]


def test_apply_rate_and_log(client):
    h = auth(client)
    hid = client.get("/api/hotels", headers=h).json()[0]["id"]
    cal = client.get(f"/api/hotels/{hid}/calendar", headers=h).json()
    night = next(d for d in cal["days"] if d["i"] >= 1)
    r = client.post(f"/api/hotels/{hid}/days/{night['k']}/rate", json={"rate": 7999}, headers=h)
    assert r.status_code == 200, r.text
    d = client.get(f"/api/hotels/{hid}/days/{night['k']}", headers=h).json()
    assert d["day"]["applied"] and d["day"]["rate"] == 7999
    log = client.get(f"/api/hotels/{hid}/reports/ratelog", headers=h).json()
    assert "7999" in str(log)
    assert client.post(f"/api/hotels/{hid}/days/{night['k']}/rate", json={"rate": 100}, headers=h).status_code == 400


def test_apply_all_clears_alerts(client):
    h = auth(client)
    hid = client.get("/api/hotels", headers=h).json()[1]["id"]
    before = client.get(f"/api/hotels/{hid}/meta", headers=h).json()["badges"]["calendar"]
    r = client.post(f"/api/hotels/{hid}/rates/apply-recommendations", headers=h).json()
    assert r["applied"] == before
    assert client.get(f"/api/hotels/{hid}/meta", headers=h).json()["badges"]["calendar"] == 0


def test_review_and_group(client):
    h = auth(client)
    hid = client.get("/api/hotels", headers=h).json()[0]["id"]
    rep = client.get(f"/api/hotels/{hid}/reputation", headers=h).json()
    pending = [r for r in rep["reviews"] if r["status"] == "pending"]
    r = client.post(f"/api/hotels/{hid}/reviews/{pending[0]['id']}/approve", json={"reply": "Thank you"}, headers=h)
    assert r.status_code == 200
    assert client.get(f"/api/hotels/{hid}/reputation", headers=h).json()["pending"] == len(pending) - 1
    g = client.get(f"/api/hotels/{hid}/group", headers=h).json()
    body = {**g["input"], "rate": 9000}
    r = client.put(f"/api/hotels/{hid}/group", json=body, headers=h)
    assert r.status_code == 200 and r.json()["input"]["rate"] == 9000


def test_owner_sees_only_own_hotel_and_cannot_price(client):
    h = auth(client, "owner@revenuedesk.app")
    hotels = client.get("/api/hotels", headers=h).json()
    assert len(hotels) == 1
    hid = hotels[0]["id"]
    cal = client.get(f"/api/hotels/{hid}/calendar", headers=h).json()
    night = next(d for d in cal["days"] if d["i"] >= 1)
    assert client.post(f"/api/hotels/{hid}/days/{night['k']}/rate", json={"rate": 7999}, headers=h).status_code == 403
    assert client.get(f"/api/hotels/{hid + 1}/today", headers=h).status_code == 404
    assert client.get("/api/team", headers=h).status_code == 403


def test_signup_creates_isolated_org(client):
    r = client.post("/api/auth/signup", json={"org_name": "Lakeview Hotels", "name": "Asha", "email": "asha@lakeview.com", "password": "secret123"})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    mine = client.get("/api/hotels", headers=h).json()
    demo = client.get("/api/hotels", headers=auth(client)).json()
    assert len(mine) == 3 and not {x["id"] for x in mine} & {x["id"] for x in demo}
    assert client.get(f"/api/hotels/{demo[0]['id']}/today", headers=h).status_code == 404
    r = client.post("/api/team", json={"name": "GM", "email": "gm@lakeview.com", "password": "secret123", "role": "gm", "hotel_ids": [mine[0]["id"]]}, headers=h)
    assert r.status_code == 200
    r = client.post("/api/hotels", json={"name": "Lakeview Annex", "city": "Nainital", "template": "aravali"}, headers=h)
    assert r.status_code == 200
    assert len(client.get("/api/hotels", headers=h).json()) == 4
