from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import analytics
from ..analytics import HotelData
from ..auth import SETTINGS_ROLES, current_user, require
from ..db import get_db
from ..deps import audit, get_hotel, visible_hotels
from ..models import Hotel, User
from ..reports import REPORTS, build_report
from ..schemas import HotelIn, HotelPatch

router = APIRouter(prefix="/api")


def hotel_out(h: Hotel, hd: HotelData | None = None) -> dict:
    return {"id": h.id, "name": h.name, "city": h.city, "kind": h.kind, "timezone": h.timezone, "currency": h.currency,
            "floor": h.floor, "ceiling": h.ceiling, "staah_max_id": h.staah_max_id, "staah_property_id": h.staah_property_id,
            "rooms": hd.cap if hd else None}


def _valid_tz(tz: str):
    from zoneinfo import ZoneInfo

    try:
        ZoneInfo(tz)
    except Exception:
        raise HTTPException(400, f"Unknown timezone {tz}")


@router.get("/hotels")
def list_hotels(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [hotel_out(h) for h in visible_hotels(user, db)]


@router.post("/hotels")
def add_hotel(body: HotelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, {"admin"}, "add hotels")
    _valid_tz(body.timezone)
    h = Hotel(org_id=user.org_id, **body.model_dump())
    db.add(h)
    db.flush()
    audit(db, user, "hotel.create", h, name=h.name)
    db.commit()
    return hotel_out(h)


@router.patch("/hotels/{hid}")
def edit_hotel(hid: int, body: HotelPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, SETTINGS_ROLES, "change hotel settings")
    h = get_hotel(hid, user, db)
    patch = body.model_dump(exclude_unset=True)
    if "timezone" in patch and patch["timezone"]:
        _valid_tz(patch["timezone"])
    floor = patch.get("floor", h.floor)
    ceiling = patch.get("ceiling", h.ceiling)
    if floor is not None and ceiling is not None and floor >= ceiling:
        raise HTTPException(400, "Floor must be below ceiling")
    before = {k: getattr(h, k) for k in patch}
    for k, v in patch.items():
        setattr(h, k, v)
    audit(db, user, "hotel.update", h, before=before, after=patch)
    db.commit()
    return hotel_out(h)


@router.get("/portfolio")
def portfolio(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = []
    for h in visible_hotels(user, db):
        hd = HotelData(db, h)
        rows.append({"hotel": hotel_out(h, hd), "summary": analytics.summary(hd)})
    return {"rows": rows}


# --------------------------------------------------------------- per hotel
def data(hid: int, user: User, db: Session) -> HotelData:
    return HotelData(db, get_hotel(hid, user, db))


@router.get("/hotels/{hid}/meta")
def meta(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    hd = data(hid, user, db)
    return {**hotel_out(hd.h, hd), "today": hd.today.isoformat(), "freshness": analytics.freshness(hd),
            "gaps": analytics.setup_gaps(hd), "roomtypes": [{"name": r.name, "count": r.count} for r in hd.base_rooms]}


@router.get("/hotels/{hid}/today")
def today(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return analytics.today_view(data(hid, user, db))


@router.get("/hotels/{hid}/calendar")
def calendar(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return analytics.calendar_view(data(hid, user, db))


@router.get("/hotels/{hid}/days/{k}")
def day(hid: int, k: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    try:
        d = date.fromisoformat(k)
    except ValueError:
        raise HTTPException(400, "Date must be YYYY-MM-DD")
    return analytics.day_detail(data(hid, user, db), d)


@router.get("/hotels/{hid}/pace")
def pace(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return analytics.pace_view(data(hid, user, db))


@router.get("/hotels/{hid}/channels")
def channels(hid: int, days: int = 90, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return analytics.channels_view(data(hid, user, db), max(7, min(days, 365)))


@router.get("/hotels/{hid}/reports")
def report_list(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    return [{"id": r[0], "title": r[1], "sub": r[2]} for r in REPORTS]


@router.get("/hotels/{hid}/reports/{rep}")
def report(hid: int, rep: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    out = build_report(data(hid, user, db), rep)
    if not out:
        raise HTTPException(404, "Unknown report")
    return out

