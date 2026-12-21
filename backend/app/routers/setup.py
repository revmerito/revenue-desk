"""Hotel settings: room types, channels, budget, events, and the STAAH connection."""

from datetime import date, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..auth import SETTINGS_ROLES, current_user, require
from ..config import get_settings
from ..crypto import seal, unseal
from ..db import SessionLocal, get_db
from ..deps import audit, get_hotel
from ..models import AuditLog, Budget, Channel, Event, Hotel, RoomType, StaahConnection, SyncRun, User
from ..schemas import BudgetRow, ChannelPatch, EventIn, RoomPatch, StaahIn, StaahWebLoginIn, StaahWebOtpIn, SyncIn
from ..staah import sync
from ..staah.base import StaahError
from ..staah.sync import utcnow

router = APIRouter(prefix="/api/hotels/{hid}")


def settings_hotel(hid: int, user: User, db: Session) -> Hotel:
    require(user, SETTINGS_ROLES, "change hotel settings")
    return get_hotel(hid, user, db)


# ------------------------------------------------------------------ room types
def room_out(r: RoomType) -> dict:
    return {"id": r.id, "staah_room_id": r.staah_room_id, "name": r.name, "parent": r.parent_staah_room_id, "count": r.count, "active": r.active}


@router.get("/rooms")
def rooms(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    return [room_out(r) for r in db.scalars(select(RoomType).where(RoomType.hotel_id == hid).order_by(RoomType.priority, RoomType.id))]


@router.patch("/rooms/{rid}")
def edit_room(hid: int, rid: int, body: RoomPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    r = db.get(RoomType, rid)
    if not r or r.hotel_id != hid:
        raise HTTPException(404, "Room type not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(r, k, v)
    audit(db, user, "room.update", h, room=r.name, **body.model_dump(exclude_unset=True))
    db.commit()
    return room_out(r)


# ------------------------------------------------------------------ channels
def channel_out(c: Channel) -> dict:
    return {"id": c.id, "staah_channel_id": c.staah_channel_id, "name": c.name, "enabled": c.enabled,
            "commission_pct": c.commission_pct, "gst_on_commission": c.gst_on_commission}


@router.get("/channel-settings")
def channel_settings(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    return [channel_out(c) for c in db.scalars(select(Channel).where(Channel.hotel_id == hid).order_by(Channel.name))]


@router.patch("/channel-settings/{cid}")
def edit_channel(hid: int, cid: int, body: ChannelPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    c = db.get(Channel, cid)
    if not c or c.hotel_id != hid:
        raise HTTPException(404, "Channel not found")
    if body.clear_commission:
        c.commission_pct = None
    elif body.commission_pct is not None:
        c.commission_pct = body.commission_pct
    if body.gst_on_commission is not None:
        c.gst_on_commission = body.gst_on_commission
    audit(db, user, "channel.update", h, channel=c.name, commission=c.commission_pct, gst=c.gst_on_commission)
    db.commit()
    return channel_out(c)


# ------------------------------------------------------------------ budget
@router.get("/budgets")
def budgets(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    return [{"month": b.month, "occ": b.occ, "adr": b.adr} for b in db.scalars(select(Budget).where(Budget.hotel_id == hid).order_by(Budget.month))]


@router.put("/budgets")
def save_budgets(hid: int, body: list[BudgetRow], user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    have = {b.month: b for b in db.scalars(select(Budget).where(Budget.hotel_id == hid))}
    for r in body:
        b = have.get(r.month)
        if r.occ is None and r.adr is None:
            if b:
                db.delete(b)
            continue
        if not b:
            b = Budget(hotel_id=hid, month=r.month)
            db.add(b)
        b.occ, b.adr = r.occ, r.adr
    audit(db, user, "budget.save", h, months=[r.month for r in body])
    db.commit()
    return budgets(hid, user, db)


# ------------------------------------------------------------------ events
def event_out(e: Event) -> dict:
    return {"id": e.id, "name": e.name, "date_from": e.date_from.isoformat(), "date_to": e.date_to.isoformat(), "impact": e.impact}


@router.get("/events")
def events(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    return [event_out(e) for e in db.scalars(select(Event).where(Event.hotel_id == hid).order_by(Event.date_from))]


@router.post("/events")
def add_event(hid: int, body: EventIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    try:
        a, b = date.fromisoformat(body.date_from), date.fromisoformat(body.date_to)
    except ValueError:
        raise HTTPException(400, "Dates must be YYYY-MM-DD")
    if b < a:
        raise HTTPException(400, "End date is before start date")
    e = Event(hotel_id=hid, name=body.name, date_from=a, date_to=b, impact=body.impact)
    db.add(e)
    audit(db, user, "event.add", h, name=body.name, date_from=body.date_from, date_to=body.date_to)
    db.commit()
    return event_out(e)


@router.delete("/events/{eid}")
def del_event(hid: int, eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    e = db.get(Event, eid)
    if not e or e.hotel_id != hid:
        raise HTTPException(404, "Event not found")
    audit(db, user, "event.delete", h, name=e.name)
    db.delete(e)
    db.commit()
    return {"message": "Event removed"}


# ------------------------------------------------------------------ STAAH connection
def run_out(r: SyncRun) -> dict:
    iso = lambda x: x.isoformat() + "Z" if x else None  # noqa: E731
    return {"id": r.id, "kind": r.kind, "status": r.status, "started_at": iso(r.started_at), "finished_at": iso(r.finished_at),
            "calls": r.calls, "rows": r.rows, "message": r.message}


@router.get("/staah")
def staah_status(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = get_hotel(hid, user, db)
    c = db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == hid))
    runs = db.scalars(select(SyncRun).where(SyncRun.hotel_id == hid).order_by(SyncRun.id.desc()).limit(20))
    iso = lambda x: x.isoformat() + "Z" if x else None  # noqa: E731
    conn = None
    if c:
        sec = unseal(c.secret)
        # Never return the secret itself, only which parts are present
        conn = {"mode": c.mode, "status": c.status, "last_error": c.last_error, "saved_at": iso(c.saved_at), "saved_by": c.saved_by,
                "has": sorted(k for k, v in sec.items() if v), "last_setup_at": iso(c.last_setup_at), "last_ari_at": iso(c.last_ari_at),
                "last_bookings_at": iso(c.last_bookings_at), "history_from": c.history_from.isoformat() if c.history_from else None}
    return {"max_id": h.staah_max_id, "property_id": h.staah_property_id, "connection": conn, "runs": [run_out(r) for r in runs],
            "running": any(r.status == "running" for r in db.scalars(select(SyncRun).where(SyncRun.hotel_id == hid, SyncRun.status == "running")))}


@router.put("/staah")
def staah_save(hid: int, body: StaahIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    if body.mode == "web":
        if not (body.token and body.propid):
            raise HTTPException(400, "Paste the Authorization and propid headers")
        if not h.staah_max_id:
            raise HTTPException(400, "Enter the STAAH Max ID on the Property tab first")
        secret = {"token": body.token.strip(), "propid": body.propid.strip(), "property_auth_key": (body.property_auth_key or "").strip()}
    else:
        if not (body.client_id and body.client_secret):
            raise HTTPException(400, "Enter the client ID and client secret")
        secret = {"client_id": body.client_id.strip(), "client_secret": body.client_secret.strip()}
    c = db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == hid))
    if not c:
        c = StaahConnection(hotel_id=hid, mode=body.mode, secret="")
        db.add(c)
    c.mode, c.secret, c.status, c.last_error, c.saved_at, c.saved_by = body.mode, seal(secret), "new", None, utcnow(), user.name
    audit(db, user, "staah.connect", h, mode=body.mode)
    db.commit()
    return {"message": "STAAH connection saved. Run a sync to check it."}


def _store_web_session(db: Session, hid: int, user: User, token: str, propid: str, property_auth_key: str | None):
    c = db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == hid))
    secret = {"token": token, "propid": propid or "", "property_auth_key": property_auth_key or ""}
    if not c:
        c = StaahConnection(hotel_id=hid, mode="web", secret="")
        db.add(c)
    c.mode, c.secret, c.status, c.last_error, c.saved_at, c.saved_by = "web", seal(secret), "new", None, utcnow(), user.name


@router.post("/staah/web-login")
def staah_web_login(hid: int, body: StaahWebLoginIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Step 1 of a STAAH login from inside Revenue Desk. The password is forwarded to STAAH
    and never stored; only the token STAAH returns is kept. If STAAH asks for an OTP, the
    caller gets a short-lived otp_token to finish with /staah/web-login/otp."""
    h = settings_hotel(hid, user, db)
    from ..staah.auth import StaahWebAuth

    cl = StaahWebAuth(get_settings().staah_web_base, pause=get_settings().staah_pause)
    try:
        res = cl.login(body.property_id.strip(), body.username.strip(), body.password, body.captcha)
    except StaahError as e:
        raise HTTPException(400, str(e))
    finally:
        cl.close()
    if res["token"]:
        _store_web_session(db, hid, user, res["token"], res["propid"] or body.property_id, res["property_auth_key"])
        audit(db, user, "staah.web_login", h, otp=False)
        db.commit()
        return {"status": "connected", "message": "Logged in to STAAH. Run a sync to check it."}
    audit(db, user, "staah.web_login", h, otp=True)
    db.commit()
    # otp_token is a login handle, not the session token; the browser passes it back with the OTP
    return {"status": "otp_required", "otp_token": res["otp_token"], "propid": res["propid"], "property_auth_key": res["property_auth_key"]}


@router.post("/staah/web-login/otp")
def staah_web_login_otp(hid: int, body: StaahWebOtpIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    from ..staah.auth import StaahWebAuth

    cl = StaahWebAuth(get_settings().staah_web_base, pause=get_settings().staah_pause)
    try:
        res = cl.verify_otp(body.otp.strip(), body.otp_token)
    except StaahError as e:
        raise HTTPException(400, str(e))
    finally:
        cl.close()
    _store_web_session(db, hid, user, res["token"], res["propid"] or body.propid, res["property_auth_key"] or body.property_auth_key)
    audit(db, user, "staah.web_login_otp", h)
    db.commit()
    return {"status": "connected", "message": "Logged in to STAAH. Run a sync to check it."}


@router.delete("/staah")
def staah_delete(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    db.execute(delete(StaahConnection).where(StaahConnection.hotel_id == hid))
    audit(db, user, "staah.disconnect", h)
    db.commit()
    return {"message": "STAAH disconnected. Synced data is kept."}


def _sync_job(hid: int, kinds: list[str], months: int):
    with SessionLocal() as db:
        h = db.get(Hotel, hid)
        if h:
            sync.run(db, h, kinds, months)


@router.post("/staah/sync")
def staah_sync(hid: int, body: SyncIn, bg: BackgroundTasks, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h = settings_hotel(hid, user, db)
    if "snapshot" not in body.kinds or len(body.kinds) > 1:
        if not db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == hid)):
            raise HTTPException(400, "Connect STAAH first")
    stale = utcnow() - timedelta(minutes=45)
    if db.scalar(select(SyncRun.id).where(SyncRun.hotel_id == hid, SyncRun.status == "running", SyncRun.started_at > stale)):
        raise HTTPException(409, "A sync is already running for this hotel")
    if "history" in body.kinds and not body.history_months:
        raise HTTPException(400, "Choose how many months of history to pull")
    audit(db, user, "staah.sync", h, kinds=body.kinds, months=body.history_months)
    db.commit()
    bg.add_task(_sync_job, hid, list(body.kinds), body.history_months)
    return {"message": "Sync started. This page updates as it runs."}


@router.get("/audit")
def audit_log(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    rows = db.scalars(select(AuditLog).where(AuditLog.hotel_id == hid).order_by(AuditLog.id.desc()).limit(100))
    return [{"at": a.at.isoformat() + "Z", "by": a.user_name, "action": a.action, "detail": a.detail} for a in rows]
