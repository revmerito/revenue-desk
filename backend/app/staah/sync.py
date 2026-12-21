"""Pulls STAAH data into our tables. Read only towards STAAH."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..crypto import unseal
from ..models import AriDay, Channel, Hotel, OtbSnapshot, Reservation, ReservationNight, RoomType, StaahConnection, StaahSession, SyncRun
from .base import ON_BOOKS, BookingDetail, BookingInfo, StaahAuthError, StaahClient, StaahError
from .partner import StaahPartnerClient
from .web import StaahWebClient

log = logging.getLogger("rd.staah")
MAX_DETAILS_PER_RUN = 300
SWEEP_DAYS = 180


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def local_today(hotel: Hotel) -> date:
    try:
        return datetime.now(ZoneInfo(hotel.timezone or "Asia/Kolkata")).date()
    except Exception:
        return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def client_for(db: Session, hotel: Hotel, conn: StaahConnection) -> StaahClient:
    """Builds a client for one hotel. Credentials come from the group login (StaahSession) when
    there is one; a hotel may still carry its own pasted secret (single-hotel fallback)."""
    s = get_settings()
    sess = db.scalar(select(StaahSession).where(StaahSession.org_id == hotel.org_id))
    hsec = unseal(conn.secret) if conn.secret else {}
    gsec = unseal(sess.secret) if sess else {}
    mode = (hsec and conn.mode) or (sess.mode if sess else conn.mode)
    if mode == "partner":
        cid = hsec.get("client_id") or gsec.get("client_id", "")
        csec = hsec.get("client_secret") or gsec.get("client_secret", "")
        return StaahPartnerClient(s.staah_partner_base, s.staah_partner_token_path, s.staah_partner_ari_path, s.staah_partner_bookings_path,
                                  cid, csec, pause=s.staah_pause)
    # web: the pasted session token can come from the group session, propid is per hotel.
    # (A superadmin token cannot call legacy/passthrough on its own and "open property"
    # only yields a browser redirect, not a server token — see staah/group.open_property —
    # so each hotel carries its own propid, captured from a logged-in request or Discover.)
    token = hsec.get("token") or gsec.get("token")
    if not hsec.get("token") and gsec.get("exp") and datetime.fromisoformat(gsec["exp"]) <= utcnow():
        raise StaahAuthError("The group STAAH login has expired. Sign in again on Connect STAAH.")
    propid = hsec.get("propid") or hotel.staah_propid
    pak = hsec.get("property_auth_key") or gsec.get("property_auth_key")
    if not (hotel.staah_max_id and token and propid):
        raise StaahError("This hotel needs a STAAH Max ID, a group login (or pasted token), and its propid.")
    return StaahWebClient(s.staah_web_base, hotel.staah_max_id, token, propid, pak, pause=s.staah_pause)


# ------------------------------------------------------------------ setup
def sync_setup(db: Session, hotel: Hotel, c: StaahClient) -> int:
    n = 0
    existing = {r.staah_room_id: r for r in db.scalars(select(RoomType).where(RoomType.hotel_id == hotel.id))}
    for r in c.room_types():
        rt = existing.get(r.staah_room_id)
        if not rt:
            rt = RoomType(hotel_id=hotel.id, staah_room_id=r.staah_room_id, name=r.name)
            db.add(rt)
            existing[r.staah_room_id] = rt
        rt.name, rt.parent_staah_room_id, rt.priority = r.name, r.parent, r.priority
        if r.count and not rt.count:
            rt.count = r.count
        n += 1
    chans = {ch.staah_channel_id: ch for ch in db.scalars(select(Channel).where(Channel.hotel_id == hotel.id))}
    for ch in c.channels():
        row = chans.get(ch.staah_channel_id)
        if not row:
            db.add(Channel(hotel_id=hotel.id, staah_channel_id=ch.staah_channel_id, name=ch.name, enabled=ch.enabled))
        else:
            row.name, row.enabled = ch.name, ch.enabled
        n += 1
    return n


# ------------------------------------------------------------------ rates and inventory
def sync_ari(db: Session, hotel: Hotel, c: StaahClient, start: date, days: int) -> int:
    rows = c.ari(start, days)
    now = utcnow()
    current = {(a.staah_room_id, a.rate_plan_id, a.stay_date): a for a in db.scalars(
        select(AriDay).where(AriDay.hotel_id == hotel.id, AriDay.stay_date >= start, AriDay.stay_date < start + timedelta(days=days)))}
    rooms = {r.staah_room_id: r for r in db.scalars(select(RoomType).where(RoomType.hotel_id == hotel.id))}
    for r in rows:
        a = current.get((r.staah_room_id, r.rate_plan_id, r.stay_date))
        if not a:
            a = AriDay(hotel_id=hotel.id, staah_room_id=r.staah_room_id, rate_plan_id=r.rate_plan_id, stay_date=r.stay_date)
            db.add(a)
        a.rate, a.avail, a.total_rooms, a.min_stay, a.max_stay = r.rate, r.avail, r.total_rooms, r.min_stay, r.max_stay
        a.cta, a.ctd, a.stop_sell, a.synced_at = r.cta, r.ctd, r.stop_sell, now
        if not r.rate_plan_id and r.staah_room_id not in rooms:
            rooms[r.staah_room_id] = RoomType(hotel_id=hotel.id, staah_room_id=r.staah_room_id, name=f"Room {r.staah_room_id}")
            db.add(rooms[r.staah_room_id])
        rt = rooms.get(r.staah_room_id)
        if rt is not None and not r.rate_plan_id and r.total_rooms and not rt.count:
            rt.count = r.total_rooms
    return len(rows)


# ------------------------------------------------------------------ bookings
def build_nights(res: Reservation, b: BookingInfo, detail: BookingDetail | None) -> bool:
    """Replaces the reservation's nights. Returns True when revenue came from day-wise rates."""
    res.nights.clear()
    if detail and detail.lines:
        a = sum(sum(ln.nightly) * ln.rooms for ln in detail.lines)
        b_ = sum(sum(ln.nightly) for ln in detail.lines)
        # STAAH's baseRate is per room in some bookings and per line in others: use whichever matches the room total.
        per_room = True
        if detail.room_total and a and b_:
            per_room = abs(a - detail.room_total) <= abs(b_ - detail.room_total)
        for ln in detail.lines:
            nights = max(1, (b.departure - b.arrival).days)
            for i in range(nights):
                rate = ln.nightly[i] if i < len(ln.nightly) else (ln.nightly[-1] if ln.nightly else 0)
                res.nights.append(ReservationNight(hotel_id=res.hotel_id, stay_date=b.arrival + timedelta(days=i), staah_room_id=ln.staah_room_id,
                                                   rooms=ln.rooms, revenue=rate * ln.rooms if per_room else rate))
        return True
    total = b.total_amount or 0
    room_nights = sum(max(1, (ln.departure - ln.arrival).days) * ln.rooms for ln in b.lines) or 1
    for ln in b.lines:
        for i in range(max(1, (ln.departure - ln.arrival).days)):
            res.nights.append(ReservationNight(hotel_id=res.hotel_id, stay_date=ln.arrival + timedelta(days=i), staah_room_id=ln.staah_room_id,
                                               rooms=ln.rooms, revenue=total * ln.rooms / room_nights))
    return False


def upsert_booking(db: Session, hotel: Hotel, b: BookingInfo, c: StaahClient | None, budget: list[int]) -> Reservation:
    res = db.scalar(select(Reservation).where(Reservation.hotel_id == hotel.id, Reservation.source == "staah", Reservation.external_id == b.external_id))
    changed = res is None or res.modified_at != b.modified_at or res.status != b.status
    # dates, rooms or amount changed: nightly revenue must be rebuilt; a status change alone keeps it
    reshaped = res is None or (res.arrival, res.departure, res.rooms, res.total_amount) != (b.arrival, b.departure, b.rooms, b.total_amount)
    was_cancelled = res is not None and res.status == "cancelled"
    if res is None:
        res = Reservation(hotel_id=hotel.id, source="staah", external_id=b.external_id, booked_at=b.booked_at,
                          arrival=b.arrival, departure=b.departure, status=b.status)
        db.add(res)
    res.channel_id, res.channel_name, res.channel_ref = b.channel_id, b.channel_name, b.channel_ref
    res.booked_at, res.modified_at, res.arrival, res.departure = b.booked_at, b.modified_at, b.arrival, b.departure
    res.rooms, res.total_amount, res.currency, res.status, res.synced_at = b.rooms, b.total_amount, b.currency, b.status, utcnow()
    if b.status == "cancelled" and not was_cancelled:
        res.cancelled_at = b.modified_at or utcnow()
    elif b.status != "cancelled":
        res.cancelled_at = None
    if (changed and reshaped) or not res.nights:
        detail = None
        recent = b.departure >= local_today(hotel) - timedelta(days=45)
        if c is not None and b.status in ON_BOOKS and recent and budget[0] > 0:
            budget[0] -= 1
            try:
                detail = c.booking_detail(b.external_id)
            except StaahAuthError:
                raise
            except StaahError as e:
                log.warning("detail %s failed: %s", b.external_id, e)
        res.detail_synced = build_nights(res, b, detail)
    return res


def sync_bookings(db: Session, hotel: Hotel, c: StaahClient, booked_from: date, booked_to: date, details: bool = True) -> int:
    n, budget = 0, [MAX_DETAILS_PER_RUN if details else 0]
    known = {ch.staah_channel_id for ch in db.scalars(select(Channel).where(Channel.hotel_id == hotel.id))}
    d = booked_from
    while d <= booked_to:
        e = min(booked_to, d + timedelta(days=30))
        for b in c.bookings(d, e):
            upsert_booking(db, hotel, b, c if details else None, budget)
            if b.channel_id and b.channel_id not in known:
                db.add(Channel(hotel_id=hotel.id, staah_channel_id=b.channel_id, name=b.channel_name or f"Channel {b.channel_id}"))
                known.add(b.channel_id)
            n += 1
        db.flush()
        d = e + timedelta(days=1)
    return n


# ------------------------------------------------------------------ nightly snapshot
def take_snapshot(db: Session, hotel: Hotel, on: date | None = None) -> int:
    from ..analytics import otb_by_night

    on = on or local_today(hotel)
    db.execute(delete(OtbSnapshot).where(OtbSnapshot.hotel_id == hotel.id, OtbSnapshot.snapshot_date == on))
    nights = otb_by_night(db, hotel.id, on, on + timedelta(days=365))
    for d, (rooms, rev) in nights.items():
        db.add(OtbSnapshot(hotel_id=hotel.id, snapshot_date=on, stay_date=d, rooms=rooms, revenue=rev))
    return len(nights)


def _group_session(db: Session, hotel: Hotel, conn: StaahConnection | None) -> StaahSession | None:
    """The group login, when this hotel uses it (no secret of its own)."""
    if conn is None or conn.secret:
        return None
    return db.scalar(select(StaahSession).where(StaahSession.org_id == hotel.org_id))


# ------------------------------------------------------------------ one run
def run(db: Session, hotel: Hotel, kinds: list[str], history_months: int = 0) -> list[SyncRun]:
    """kinds: setup, ari, bookings, sweep, history, snapshot. Each is recorded as a SyncRun."""
    conn = db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == hotel.id))
    runs = []
    if not conn and kinds != ["snapshot"]:
        raise StaahError("STAAH is not connected for this hotel")
    client = None
    try:
        for kind in kinds:
            sr = SyncRun(hotel_id=hotel.id, kind=kind)
            db.add(sr)
            db.commit()
            runs.append(sr)
            try:
                if kind != "snapshot" and client is None:
                    client = client_for(db, hotel, conn)
                today = local_today(hotel)
                if kind == "setup":
                    sr.rows = sync_setup(db, hotel, client)
                    conn.last_setup_at = utcnow()
                elif kind == "ari":
                    sr.rows = sync_ari(db, hotel, client, today, get_settings().staah_ari_days)
                    conn.last_ari_at = utcnow()
                elif kind == "bookings":
                    since = (conn.last_bookings_at.date() - timedelta(days=2)) if conn.last_bookings_at else today - timedelta(days=30)
                    sr.rows = sync_bookings(db, hotel, client, since, today)
                    conn.last_bookings_at = utcnow()
                    if not conn.history_from or conn.history_from > since:
                        conn.history_from = since
                elif kind == "sweep":
                    sr.rows = sync_bookings(db, hotel, client, today - timedelta(days=SWEEP_DAYS), today)
                    sr.message = f"Re-read bookings made in the last {SWEEP_DAYS} days"
                elif kind == "history":
                    start = today - timedelta(days=int(history_months * 30.5))
                    stop = (conn.history_from or today) - timedelta(days=1)
                    if start <= stop:
                        sr.rows = sync_bookings(db, hotel, client, start, stop, details=False)
                        conn.history_from = start
                    sr.message = f"Bookings made from {start.isoformat()}"
                elif kind == "snapshot":
                    sr.rows = take_snapshot(db, hotel, today)
                else:
                    raise StaahError(f"Unknown sync kind {kind}")
                sr.status = "ok"
                if conn and kind != "snapshot":
                    conn.status, conn.last_error = "ok", None
                    sess = _group_session(db, hotel, conn)
                    if sess and sess.status != "ok":
                        sess.status, sess.last_error = "ok", None
            except StaahAuthError as e:
                db.rollback()
                sr.status, sr.message = "error", str(e)
                if conn:
                    conn.status, conn.last_error = "expired", str(e)
                sess = _group_session(db, hotel, conn)
                if sess:
                    sess.status, sess.last_error = "expired", str(e)
                sr.finished_at, sr.calls = utcnow(), getattr(client, "calls", 0)
                db.commit()
                break
            except Exception as e:  # recorded on the run, shown on the Data sources page
                db.rollback()
                log.exception("sync %s failed for hotel %s", kind, hotel.id)
                sr.status, sr.message = "error", str(e)[:500]
                if conn:
                    conn.status, conn.last_error = "error", str(e)[:500]
            sr.finished_at, sr.calls = utcnow(), getattr(client, "calls", 0)
            db.commit()
    finally:
        if client is not None:
            client.close()
    return runs
