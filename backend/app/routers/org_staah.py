"""One STAAH login for the whole group. The token is stored once (org level) and every
hotel uses it with its own propid. Read only towards STAAH; the password is never stored."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..auth import SETTINGS_ROLES, current_user, require
from ..config import get_settings
from ..crypto import seal, unseal
from ..db import get_db
from ..deps import audit
from ..models import Hotel, StaahConnection, StaahSession, User
from ..schemas import StaahImportIn, StaahIn, StaahWebLoginIn, StaahWebOtpIn
from ..staah.auth import StaahWebAuth, token_expiry
from ..staah.base import StaahError
from ..staah.sync import utcnow

router = APIRouter(prefix="/api/staah")


def _session(db: Session, org_id: int) -> StaahSession | None:
    return db.scalar(select(StaahSession).where(StaahSession.org_id == org_id))


def _store(db: Session, user: User, mode: str, secret: dict):
    if mode == "web":
        exp = token_expiry(secret.get("token"))
        secret = {**secret, "exp": exp.isoformat() if exp else ""}
    # a fresh login brings back every hotel that stopped on the old one
    db.execute(update(StaahConnection).where(
        StaahConnection.hotel_id.in_(select(Hotel.id).where(Hotel.org_id == user.org_id)),
        StaahConnection.secret == "", StaahConnection.status.in_(["expired", "error"])).values(status="new", last_error=None))
    s = _session(db, user.org_id)
    if not s:
        s = StaahSession(org_id=user.org_id, mode=mode, secret="")
        db.add(s)
    s.mode, s.secret, s.status, s.last_error, s.saved_at, s.saved_by = mode, seal(secret), "new", None, utcnow(), user.name
    return s


@router.get("")
def status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _session(db, user.org_id)
    hotels = db.scalars(select(Hotel).where(Hotel.org_id == user.org_id).order_by(Hotel.id))
    linked = {c.hotel_id for c in db.scalars(select(StaahConnection).where(StaahConnection.hotel_id.in_(
        select(Hotel.id).where(Hotel.org_id == user.org_id))))}
    iso = lambda x: x.isoformat() + "Z" if x else None  # noqa: E731
    sess = None
    if s:
        sec = unseal(s.secret)
        exp = sec.get("exp") or None
        sess = {"mode": s.mode, "status": s.status, "last_error": s.last_error, "saved_at": iso(s.saved_at), "saved_by": s.saved_by,
                "has": sorted(k for k, v in sec.items() if v and k != "exp"), "expires_at": exp + "Z" if exp else None}
    return {"session": sess,
            "hotels": [{"id": h.id, "name": h.name, "max_id": h.staah_max_id, "has_propid": bool(h.staah_propid),
                        "connected": h.id in linked} for h in hotels]}


@router.post("/login")
def login(body: StaahWebLoginIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Group login. One STAAH account that can see the whole group signs in once."""
    require(user, SETTINGS_ROLES, "connect STAAH")
    cl = StaahWebAuth(get_settings().staah_web_base, pause=get_settings().staah_pause)
    try:
        res = cl.login(body.property_id.strip(), body.username.strip(), body.password, body.captcha)
    except StaahError as e:
        raise HTTPException(400, str(e))
    finally:
        cl.close()
    if res["token"]:
        _store(db, user, "web", {"token": res["token"], "property_auth_key": res["property_auth_key"] or ""})
        audit(db, user, "staah.group_login", otp=False)
        db.commit()
        return {"status": "connected", "message": "Logged in to STAAH for the group. Now discover your properties."}
    audit(db, user, "staah.group_login", otp=True)
    db.commit()
    return {"status": "otp_required", "otp_token": res["otp_token"], "property_auth_key": res["property_auth_key"]}


@router.post("/login/otp")
def login_otp(body: StaahWebOtpIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, SETTINGS_ROLES, "connect STAAH")
    cl = StaahWebAuth(get_settings().staah_web_base, pause=get_settings().staah_pause)
    try:
        res = cl.verify_otp(body.otp.strip(), body.otp_token)
    except StaahError as e:
        raise HTTPException(400, str(e))
    finally:
        cl.close()
    _store(db, user, "web", {"token": res["token"], "property_auth_key": res["property_auth_key"] or body.property_auth_key or ""})
    audit(db, user, "staah.group_login_otp")
    db.commit()
    return {"status": "connected", "message": "Logged in to STAAH for the group. Now discover your properties."}


@router.put("/partner")
def partner(body: StaahIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Group Partner API credentials: one client ID/secret for every hotel."""
    require(user, SETTINGS_ROLES, "connect STAAH")
    if not (body.client_id and body.client_secret):
        raise HTTPException(400, "Enter the client ID and client secret")
    _store(db, user, "partner", {"client_id": body.client_id.strip(), "client_secret": body.client_secret.strip()})
    audit(db, user, "staah.group_partner")
    db.commit()
    return {"status": "connected", "message": "Group Partner API credentials saved."}


@router.delete("")
def disconnect(user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, SETTINGS_ROLES, "connect STAAH")
    s = _session(db, user.org_id)
    if s:
        db.delete(s)
    audit(db, user, "staah.group_disconnect")
    db.commit()
    return {"message": "Group STAAH login removed. Each hotel's synced data is kept."}


@router.post("/discover")
def discover(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """List the properties this login can see, so the user can import them as hotels."""
    require(user, SETTINGS_ROLES, "connect STAAH")
    s = _session(db, user.org_id)
    if not s or s.mode != "web":
        raise HTTPException(400, "Log in to STAAH for the group first")
    from ..staah.group import list_properties

    token = unseal(s.secret).get("token")
    try:
        rows, _shape = list_properties(get_settings().staah_web_base, token, get_settings().staah_pause)
    except StaahError as e:
        raise HTTPException(400, str(e))
    have = {h.staah_max_id: h for h in db.scalars(select(Hotel).where(Hotel.org_id == user.org_id)) if h.staah_max_id}
    for r in rows:
        r["existing_hotel_id"] = have[r["max_id"]].id if r["max_id"] in have else None
    return {"properties": rows}


@router.post("/import")
def import_properties(body: StaahImportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Create or update hotels from chosen STAAH properties and link them to the group login."""
    require(user, SETTINGS_ROLES, "connect STAAH")
    created = linked = 0
    for p in body.properties:
        h = db.scalar(select(Hotel).where(Hotel.org_id == user.org_id, Hotel.staah_max_id == p.max_id))
        if not h:
            h = Hotel(org_id=user.org_id, name=p.name, city=p.city or "", staah_max_id=p.max_id)
            db.add(h)
            db.flush()
            created += 1
        if p.propid:
            h.staah_propid = p.propid
        if not db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == h.id)):
            db.add(StaahConnection(hotel_id=h.id, mode="web", secret=""))
            linked += 1
    audit(db, user, "staah.import", count=len(body.properties), created=created)
    db.commit()
    return {"created": created, "linked": linked, "message": f"{created} hotels added, {len(body.properties)} linked to the group login."}
