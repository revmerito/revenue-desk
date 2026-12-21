import os
import tempfile
from datetime import date, datetime, timedelta

_db = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["RD_DATABASE_URL"] = f"sqlite:///{_db}"
os.environ["RD_STAAH_PAUSE"] = "0"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Reservation  # noqa: E402
from app.services import create_org_with_admin  # noqa: E402
from app.staah import sync  # noqa: E402
from app.staah.base import AriRow, BookingDetail, BookingInfo, BookingLine, ChannelInfo, DetailLine, RoomInfo  # noqa: E402
from app.staah.web import parse_ari, parse_bookings, parse_detail, skeleton  # noqa: E402

PW = "secret-pass-1"


class FakeStaah:
    """Stands in for STAAH: 2 room types (20 + 10 rooms), 3 channels, a few bookings."""

    calls = 0

    def __init__(self, today: date):
        self.t = today

    def close(self):
        pass

    def room_types(self):
        return [RoomInfo("11", "Deluxe", None, 1), RoomInfo("12", "Suite", None, 2), RoomInfo("13", "Deluxe Romance", "11", 3)]

    def channels(self):
        return [ChannelInfo("19", "Booking.com"), ChannelInfo("53", "Agoda"), ChannelInfo("1", "Direct")]

    def ari(self, start, days):
        out = []
        for i in range(days):
            d = start + timedelta(days=i)
            out.append(AriRow("11", "", d, rate=5999, avail=18, total_rooms=20, min_stay=2 if i == 3 else 1, stop_sell=False))
            out.append(AriRow("12", "", d, rate=9999, avail=10, total_rooms=10))
            out.append(AriRow("11", "77", d, rate=7499, avail=18, total_rooms=20))
        return out

    def bookings(self, a, b):
        t = self.t
        now = sync.utcnow()
        rows = [
            BookingInfo("B1", "confirmed", now - timedelta(hours=3), t + timedelta(days=2), t + timedelta(days=4), 2, "19", "Booking.com",
                        total_amount=24000, lines=[BookingLine("11", t + timedelta(days=2), t + timedelta(days=4), 2)]),
            BookingInfo("B2", "confirmed", now - timedelta(days=3), t + timedelta(days=2), t + timedelta(days=3), 1, "53", "Agoda",
                        total_amount=6500, lines=[BookingLine("12", t + timedelta(days=2), t + timedelta(days=3), 1)]),
            BookingInfo("B3", "cancelled", now - timedelta(days=5), t + timedelta(days=5), t + timedelta(days=6), 1, "53", "Agoda",
                        modified_at=now - timedelta(hours=2), total_amount=5000, lines=[BookingLine("11", t + timedelta(days=5), t + timedelta(days=6), 1)]),
            BookingInfo("B4", "confirmed", now - timedelta(days=20), t - timedelta(days=1), t + timedelta(days=1), 1, "1", "Direct",
                        total_amount=11000, lines=[BookingLine("11", t - timedelta(days=1), t + timedelta(days=1), 1)]),
        ]
        return iter([r for r in rows if a <= r.booked_at.date() <= b])

    def booking_detail(self, bid):
        if bid == "B1":
            return BookingDetail([DetailLine("11", "77", 2, [5500, 6500])], room_total=24000)
        return None


@pytest.fixture(scope="module")
def c():
    with TestClient(app) as client:
        with SessionLocal() as db:
            create_org_with_admin(db, "Test Hotels", "Admin", "admin@lakeview.com", PW)
            create_org_with_admin(db, "Other Group", "Other", "other@lakeview.com", PW)
            db.commit()
        yield client


def login(c, email="admin@lakeview.com"):
    r = c.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_login_required_and_signup_closed(c):
    assert c.get("/api/hotels").status_code == 401
    assert c.post("/api/auth/signup", json={"org_name": "X Hotels", "name": "X", "email": "x@lakeview.com", "password": PW}).status_code == 403


def test_fresh_org_has_no_hotels_and_honest_empty_pages(c):
    h = login(c)
    assert c.get("/api/hotels", headers=h).json() == []
    hid = c.post("/api/hotels", headers=h, json={"name": "Lake View", "city": "Lonavala"}).json()["id"]
    t = c.get(f"/api/hotels/{hid}/today", headers=h).json()
    assert t["has_bookings"] is False and t["mtd"] is None or t["mtd"]["rooms"] == 0
    assert t["cap"] is None
    assert any(a["cta"][1].startswith("settings") for a in t["actions"])
    for p in ("calendar", "pace", "channels", "reports/flash", "reports/pickup", "reports/cancel", "meta", "staah"):
        r = c.get(f"/api/hotels/{hid}/{p}", headers=h)
        assert r.status_code == 200, (p, r.text)
    assert c.get(f"/api/hotels/{hid}/reports/flash", headers=h).json()["sections"][0]["title"] == "No bookings yet"


def test_staah_connect_sync_and_real_numbers(c, monkeypatch):
    h = login(c)
    hid = c.post("/api/hotels", headers=h, json={"name": "Lagoon", "city": "Lonavala", "staah_max_id": "9999"}).json()["id"]
    assert c.post(f"/api/hotels/{hid}/staah/sync", headers=h, json={}).status_code == 400  # not connected
    r = c.put(f"/api/hotels/{hid}/staah", headers=h, json={"mode": "web", "token": "tok-123", "propid": "pid-456"})
    assert r.status_code == 200
    st = c.get(f"/api/hotels/{hid}/staah", headers=h).json()
    assert st["connection"]["has"] == ["propid", "token"]
    assert "tok-123" not in str(st)  # the secret never comes back

    monkeypatch.setattr(sync, "client_for", lambda db, hotel, conn: FakeStaah(sync.local_today(hotel)))
    r = c.post(f"/api/hotels/{hid}/staah/sync", headers=h, json={"kinds": ["setup", "ari", "bookings", "snapshot"]})
    assert r.status_code == 200, r.text
    runs = c.get(f"/api/hotels/{hid}/staah", headers=h).json()["runs"]
    assert {x["kind"]: x["status"] for x in runs} == {"setup": "ok", "ari": "ok", "bookings": "ok", "snapshot": "ok"}, runs

    meta = c.get(f"/api/hotels/{hid}/meta", headers=h).json()
    assert meta["rooms"] == 30  # base rooms only, the package room is not counted twice

    today = sync.local_today(type("H", (), {"timezone": "Asia/Kolkata"})())
    t = c.get(f"/api/hotels/{hid}/today", headers=h).json()
    n2 = next(x for x in t["next14"] if x["k"] == (today + timedelta(days=2)).isoformat())
    assert n2["otb"] == 3 and n2["revenue"] == 2 * 5500 + 6500 and n2["bar"] == 5999 and n2["avail"] == 28
    assert n2["p1"] == 2 and n2["p7"] == 3
    n5 = next(x for x in t["next14"] if x["k"] == (today + timedelta(days=5)).isoformat())
    assert n5["otb"] == 0 and n5["p1"] == -1  # cancelled 2 hours ago
    assert t["pickup1"] == 2 * 2 - 1  # B1 two rooms × two nights, minus the cancellation
    n3 = next(x for x in t["next14"] if x["k"] == (today + timedelta(days=3)).isoformat())
    assert "Min 2 nights" in n3["tags"]

    d = c.get(f"/api/hotels/{hid}/days/{(today + timedelta(days=2)).isoformat()}", headers=h).json()
    assert {b["channel"] for b in d["bookings"]} == {"Booking.com", "Agoda"}
    assert any(r["plan"] == "77" for r in d["roomtypes"])

    ch = c.get(f"/api/hotels/{hid}/channels", headers=h).json()
    bk = next(r for r in ch["rows"] if r["n"] == "Booking.com")
    assert bk["rn"] == 4 and bk["revenue"] == 24000 and bk["comm"] is None and ch["cost_total"] is None
    cid = next(x["id"] for x in c.get(f"/api/hotels/{hid}/channel-settings", headers=h).json() if x["name"] == "Booking.com")
    assert c.patch(f"/api/hotels/{hid}/channel-settings/{cid}", headers=h, json={"commission_pct": 0.18}).status_code == 200
    bk = next(r for r in c.get(f"/api/hotels/{hid}/channels", headers=h).json()["rows"] if r["n"] == "Booking.com")
    assert abs(bk["cost"] - 0.18 * 1.18) < 1e-9

    flash = c.get(f"/api/hotels/{hid}/reports/flash", headers=h).json()
    assert flash["sections"][0]["title"].startswith("Yesterday")
    cancel = c.get(f"/api/hotels/{hid}/reports/cancel", headers=h).json()
    tot = cancel["sections"][0]["blocks"][0]["rows"][-1]["cells"]
    assert tot[1] == 4 and tot[2] == 1

    with SessionLocal() as db:
        cols = Reservation.__table__.columns.keys()
        assert not any(k in cols for k in ("guest", "guest_name", "phone", "email"))

    # Re-running is idempotent
    c.post(f"/api/hotels/{hid}/staah/sync", headers=h, json={"kinds": ["bookings"]})
    t2 = c.get(f"/api/hotels/{hid}/today", headers=h).json()
    assert next(x for x in t2["next14"] if x["k"] == n2["k"])["otb"] == 3


def test_settings_budget_events_and_isolation(c):
    h = login(c)
    hid = c.get("/api/hotels", headers=h).json()[0]["id"]
    m = date.today().strftime("%Y-%m")
    assert c.put(f"/api/hotels/{hid}/budgets", headers=h, json=[{"month": m, "occ": 0.7, "adr": 6000}]).status_code == 200
    assert c.get(f"/api/hotels/{hid}/today", headers=h).json()["budget"] == {"occ": 0.7, "adr": 6000}
    e = c.post(f"/api/hotels/{hid}/events", headers=h, json={"name": "Diwali", "date_from": "2027-11-07", "date_to": "2027-11-09"})
    assert e.status_code == 200
    assert c.patch(f"/api/hotels/{hid}", headers=h, json={"floor": 9000, "ceiling": 5000}).status_code == 400
    assert c.patch(f"/api/hotels/{hid}", headers=h, json={"floor": 3500, "ceiling": 15000}).json()["floor"] == 3500
    assert len(c.get(f"/api/hotels/{hid}/audit", headers=h).json()) >= 3
    o = login(c, "other@lakeview.com")
    assert c.get(f"/api/hotels/{hid}/today", headers=o).status_code == 404
    assert c.get("/api/hotels", headers=o).json() == []


def test_owner_cannot_change_settings(c):
    h = login(c)
    hid = c.get("/api/hotels", headers=h).json()[0]["id"]
    assert c.post("/api/team", headers=h, json={"name": "Owner", "email": "owner@lakeview.com", "password": PW, "role": "owner", "hotel_ids": [hid]}).status_code == 200
    o = login(c, "owner@lakeview.com")
    assert c.get(f"/api/hotels/{hid}/today", headers=o).status_code == 200
    assert c.patch(f"/api/hotels/{hid}", headers=o, json={"floor": 1000}).status_code == 403
    assert c.put(f"/api/hotels/{hid}/staah", headers=o, json={"mode": "web", "token": "x", "propid": "y"}).status_code == 403


def _fake_auth(monkeypatch, *, otp=False, captcha=False):
    from app.routers import org_staah
    from app.staah.base import StaahAuthError

    class FakeAuth:
        def __init__(self, *a, **k):
            pass

        def close(self):
            pass

        def login(self, property_id, username, password, cap=None):
            if captcha:
                raise StaahAuthError("STAAH asked for its reCAPTCHA. ... use the Partner API instead.")
            assert password == "my-staah-pass"  # forwarded, never stored
            if otp:
                return {"token": None, "otp_token": "otp-handle-1", "propid": None, "property_auth_key": None, "otp_required": True, "status": 200, "shape": {}}
            return {"token": "grp-tok", "otp_token": None, "propid": None, "property_auth_key": None, "otp_required": False, "status": 200, "shape": {}}

        def verify_otp(self, o, otp_token):
            assert o == "123456" and otp_token == "otp-handle-1"
            return {"token": "grp-tok", "otp_token": None, "propid": None, "property_auth_key": "pak", "status": 200, "shape": {}}

    monkeypatch.setattr(org_staah, "StaahWebAuth", FakeAuth)


def test_group_login_otp_and_captcha(c, monkeypatch):
    """One STAAH login for the whole group, with the OTP step; the password never comes back."""
    h = login(c)
    _fake_auth(monkeypatch, captcha=True)
    r = c.post("/api/staah/login", headers=h, json={"property_id": "778", "username": "u", "password": "my-staah-pass"})
    assert r.status_code == 400 and "Partner API" in r.json()["detail"]

    _fake_auth(monkeypatch, otp=True)
    r = c.post("/api/staah/login", headers=h, json={"property_id": "778", "username": "grp.admin", "password": "my-staah-pass"})
    assert r.json()["status"] == "otp_required" and r.json()["otp_token"] == "otp-handle-1"
    assert c.get("/api/staah", headers=h).json()["session"] is None  # nothing stored before OTP
    r = c.post("/api/staah/login/otp", headers=h, json={"otp": "123456", "otp_token": "otp-handle-1"})
    assert r.json()["status"] == "connected"
    st = c.get("/api/staah", headers=h).json()
    assert st["session"]["mode"] == "web" and "token" in st["session"]["has"]
    assert "grp-tok" not in str(st) and "my-staah-pass" not in str(st)


def test_group_login_direct_covers_many_properties(c, monkeypatch):
    """One login token is shared; discover/import creates hotels and links them with their propid."""
    h = login(c)
    _fake_auth(monkeypatch, otp=False)
    assert c.post("/api/staah/login", headers=h, json={"property_id": "", "username": "grp.admin", "password": "my-staah-pass"}).json()["status"] == "connected"

    from app.routers import org_staah
    monkeypatch.setattr(org_staah, "list_properties", lambda base, token, pause=0: (
        [{"max_id": "7374", "name": "Lagoona", "propid": "enc-7374"}, {"max_id": "8001", "name": "Seaview", "propid": "enc-8001"}], {}), raising=False)
    import app.staah.group as grp
    monkeypatch.setattr(grp, "list_properties", lambda base, token, pause=0: (
        [{"max_id": "7374", "name": "Lagoona", "propid": "enc-7374"}, {"max_id": "8001", "name": "Seaview", "propid": "enc-8001"}], {}))
    disc = c.post("/api/staah/discover", headers=h).json()["properties"]
    assert {p["max_id"] for p in disc} == {"7374", "8001"}
    imp = c.post("/api/staah/import", headers=h, json={"properties": [{"max_id": p["max_id"], "name": p["name"], "propid": p["propid"]} for p in disc]}).json()
    assert imp["created"] == 2 and imp["linked"] == 2
    hotels = {x["name"]: x for x in c.get("/api/staah", headers=h).json()["hotels"]}
    assert hotels["Lagoona"]["connected"] and hotels["Seaview"]["has_propid"]
    # a hotel now syncs with the group token (sync.client_for resolves it); verify the client builds
    from app.db import SessionLocal
    from app.models import Hotel, StaahConnection
    from app.staah.sync import client_for
    with SessionLocal() as db:
        hh = db.query(Hotel).filter_by(staah_max_id="8001").one()
        conn = db.query(StaahConnection).filter_by(hotel_id=hh.id).one()
        cl = client_for(db, hh, conn)
        assert cl.max_id == "8001" and cl.headers["propid"] == "enc-8001"
        assert cl.headers["Authorization"].endswith("grp-tok")
        cl.close()


def test_web_auth_reads_tokens_and_hides_values():
    """Parser: find the token / otp handle under several key spellings, hide values in the reported shape."""
    import httpx

    from app.staah.auth import StaahWebAuth

    a = StaahWebAuth("https://x")
    otp = a._read(httpx.Response(200, json={"data": {"otpToken": "h1"}}), step="login")
    assert otp["otp_required"] and otp["otp_token"] == "h1"
    done = a._read(httpx.Response(200, json={"data": {"access_token": "T", "propid": "P", "propertyAuthKey": "K"}}), step="otp")
    assert done["token"] == "T" and done["propid"] == "P" and done["property_auth_key"] == "K"
    from app.staah.base import StaahAuthError
    try:
        a._read(httpx.Response(401, json={}), step="login")
        assert False
    except StaahAuthError:
        pass


# ------------------------------------------------------------------ STAAH parsers
def test_parse_ari_shapes():
    data = {"deals_data": {
        "_101": {"2026-12-21": {"rate": "5,999", "avail": "12", "totalRooms": "64", "minStay": "2", "closeForArrival": "Y", "stopSell": "N"}},
        "101_9": [{"date": "2026-12-21", "rate": 7499, "avail": 12}],
        "row": {"_101": "Deluxe::0::undefined::EP::::64"},
        "masterRateId": {"x": 1}}}
    rows = {(r.staah_room_id, r.rate_plan_id): r for r in parse_ari(data)}
    base = rows[("101", "")]
    assert base.rate == 5999 and base.avail == 12 and base.total_rooms == 64 and base.min_stay == 2 and base.cta and not base.stop_sell
    assert rows[("101", "9")].rate == 7499 and rows[("101", "9")].total_rooms is None


def test_parse_bookings_drops_guest_data():
    data = {"totalRecord": 1, "totProductPage": 1, "GetBookings": {"7374001": {
        "bm_bookingsId": "7374001", "bm_channelId": "53", "bm_channelName": "Agoda", "bm_channelRefId": "AG-1",
        "bm_createDate": "2026-12-20 10:15:00", "bm_lastupdated": "2026-12-20 10:15:00",
        "bm_bookings_checkIn": "2026-12-24", "bm_bookings_checkOut": "2026-12-26", "bm_roomId": "101|102", "bm_rooms": "1|2",
        "bm_totalAmt": "21000.00", "bm_currencyCode": "INR", "bm_status": "C", "guestName": "Real Person", "guestPhone": "9999999999"}}}
    (b,) = parse_bookings(data)
    assert b.status == "confirmed" and b.rooms == 3 and b.total_amount == 21000 and b.arrival == date(2026, 12, 24)
    assert [ln.staah_room_id for ln in b.lines] == ["101", "102"]
    assert "Real Person" not in str(b.__dict__) and "9999999999" not in str(b.__dict__)


def test_parse_detail_and_skeleton():
    d = parse_detail({"roomidandpackageidrows": [{"roomId": 101, "ratePlanId": 9, "rooms": "2", "baseRate": "5000:5500"}], "RoomTotal": "21000"})
    assert d.lines[0].nightly == [5000, 5500] and d.lines[0].rooms == 2 and d.room_total == 21000
    sk = skeleton({"guestName": "Real Person", "email": "a@b.com", "phone": "9876543210", "status": "C", "date": "2026-12-21", "n": 5})
    assert sk == {"guestName": "<text 11>", "email": "<text 7>", "phone": "<text 10>", "status": "C", "date": "2026-12-21", "n": 5}


# ------------------------------------------------------------------ group session lifecycle, sweep, worker backoff
def _jwt(exp: datetime) -> str:
    import base64
    import json as _j

    enc = lambda d: base64.urlsafe_b64encode(_j.dumps(d).encode()).decode().rstrip("=")  # noqa: E731
    return f"{enc({'alg': 'none'})}.{enc({'exp': (exp - datetime(1970, 1, 1)).total_seconds()})}.sig"


def test_token_expiry_reads_jwt():
    from app.staah.auth import token_expiry

    exp = datetime(2027, 1, 2, 3, 4, 5)
    assert token_expiry(_jwt(exp)) == exp
    assert token_expiry("Bearer " + _jwt(exp)) == exp
    assert token_expiry("not-a-jwt") is None


def test_expired_group_login_stops_without_calling_staah_and_relogin_resumes(c, monkeypatch):
    from app.crypto import seal
    from app.models import Hotel, StaahConnection, StaahSession, User

    h = login(c)
    hid = c.post("/api/hotels", headers=h, json={"name": "Expiry Hotel", "city": "Lonavala", "staah_max_id": "9101"}).json()["id"]
    c.patch(f"/api/hotels/{hid}", headers=h, json={"staah_propid": "enc-9101"})
    with SessionLocal() as db:
        org = db.query(User).filter_by(email="admin@lakeview.com").one().org_id
        s = db.query(StaahSession).filter_by(org_id=org).one_or_none() or StaahSession(org_id=org, mode="web", secret="")
        s.mode, s.status = "web", "ok"
        s.secret = seal({"token": "old", "exp": (sync.utcnow() - timedelta(hours=1)).isoformat()})
        db.add(s)
        db.commit()
    assert c.post(f"/api/hotels/{hid}/staah/link", headers=h).status_code == 200

    called = []
    monkeypatch.setattr("app.staah.web.StaahWebClient._post", lambda *a, **k: called.append(1))
    with SessionLocal() as db:
        hotel = db.get(Hotel, hid)
        runs = sync.run(db, hotel, ["bookings", "ari"])
        assert [r.status for r in runs] == ["error"] and "expired" in runs[0].message  # stops at the first auth error
        assert db.query(StaahConnection).filter_by(hotel_id=hid).one().status == "expired"
        assert db.query(StaahSession).filter_by(org_id=hotel.org_id).one().status == "expired"
    assert called == []  # no request went to STAAH with a dead token

    _fake_auth(monkeypatch, otp=False)
    assert c.post("/api/staah/login", headers=h, json={"username": "grp.admin", "password": "my-staah-pass"}).json()["status"] == "connected"
    with SessionLocal() as db:
        assert db.query(StaahConnection).filter_by(hotel_id=hid).one().status == "new"  # the worker picks it up again


def test_cancellation_keeps_day_wise_revenue():
    from app.models import Hotel, Reservation, User

    with SessionLocal() as db:
        org = db.query(User).filter_by(email="admin@lakeview.com").one().org_id
        hotel = Hotel(org_id=org, name="Cancel Hotel", city="X", staah_max_id="9202")
        db.add(hotel)
        db.flush()
        t = sync.local_today(hotel)
        now = sync.utcnow()
        b = BookingInfo("C1", "confirmed", now - timedelta(days=60), t + timedelta(days=3), t + timedelta(days=5), 1, "53", "Agoda",
                        modified_at=now - timedelta(days=60), total_amount=10000, lines=[BookingLine("11", t + timedelta(days=3), t + timedelta(days=5), 1)])

        class Detail:
            calls = 0

            def booking_detail(self, bid):
                return BookingDetail([DetailLine("11", "77", 1, [4000, 6000])], room_total=10000)

        sync.upsert_booking(db, hotel, b, Detail(), [5])
        db.flush()
        b.status, b.modified_at = "cancelled", now - timedelta(hours=1)
        sync.upsert_booking(db, hotel, b, None, [0])  # the daily sweep sees the cancellation (no detail call)
        db.flush()
        res = db.query(Reservation).filter_by(hotel_id=hotel.id, external_id="C1").one()
        assert res.status == "cancelled" and res.cancelled_at is not None
        assert sorted(n.revenue for n in res.nights) == [4000, 6000]  # not flattened to an even split
        db.rollback()


def test_worker_backs_off_after_a_failed_attempt():
    from app.models import Hotel, SyncRun, User
    from app.worker import due

    with SessionLocal() as db:
        org = db.query(User).filter_by(email="admin@lakeview.com").one().org_id
        hotel = Hotel(org_id=org, name="Backoff Hotel", city="X")
        db.add(hotel)
        db.flush()
        now = sync.utcnow()
        assert set(due(db, hotel.id, now)) == {"setup", "ari", "bookings", "sweep"}
        db.add(SyncRun(hotel_id=hotel.id, kind="bookings", status="error", started_at=now - timedelta(minutes=2)))
        db.flush()
        assert "bookings" not in due(db, hotel.id, now)  # failed 2 minutes ago: wait for the interval
        assert "bookings" in due(db, hotel.id, now + timedelta(minutes=14))
        db.rollback()
