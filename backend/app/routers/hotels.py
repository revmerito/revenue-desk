from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..auth import PRICE_ROLES, REVIEW_ROLES, SETTINGS_ROLES, can_see_hotel, current_user, require
from ..config import get_settings
from ..db import get_db
from ..engine import views
from ..engine.core import HotelModel
from ..engine.fmt import fmt_d, inr
from ..engine.reports import REPORTS, build_report
from ..hotel_templates import TEMPLATE_LABELS, TEMPLATES
from ..models import Hotel, OtaItem, RateChange, RateOverride, Restriction, Review, User
from ..schemas import GroupIn, HotelIn, HotelPatch, OtaPatch, RateIn, ReplyIn
from ..services import business_now, create_hotel, load_model, review_out

router = APIRouter(prefix="/api")


def get_hotel(hid: int, user: User, db: Session) -> Hotel:
    h = db.get(Hotel, hid)
    if not h or not can_see_hotel(user, h):
        raise HTTPException(404, "Hotel not found")
    return h


def visible_hotels(user: User, db: Session) -> list[Hotel]:
    return [h for h in db.scalars(select(Hotel).where(Hotel.org_id == user.org_id).order_by(Hotel.id)) if can_see_hotel(user, h)]


def hotel_out(h: Hotel) -> dict:
    c = h.config
    return {"id": h.id, "name": h.name, "city": h.city, "kind": h.kind, "template": h.template,
            "rooms": sum(r["cap"] for r in c["roomtypes"]), "roomtypes": c["roomtypes"], "floor": c["floor"], "ceil": c["ceil"]}


# ----------------------------------------------------------------- portfolio
@router.get("/hotels")
def list_hotels(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [hotel_out(h) for h in visible_hotels(user, db)]


@router.get("/templates")
def templates():
    return [{"id": k, "label": v, "example": TEMPLATES[k]["name"]} for k, v in TEMPLATE_LABELS.items()]


@router.post("/hotels")
def add_hotel(body: HotelIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, {"admin"}, "add hotels")
    if body.template not in TEMPLATES:
        raise HTTPException(400, "Unknown template")
    h = create_hotel(db, user.org, body.template, body.name, body.city, new_seed=True)
    db.commit()
    return hotel_out(h)


@router.patch("/hotels/{hid}")
def edit_hotel(hid: int, body: HotelPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, SETTINGS_ROLES, "change hotel settings")
    h = get_hotel(hid, user, db)
    cfg = dict(h.config)
    floor = body.floor if body.floor is not None else cfg["floor"]
    ceil = body.ceil if body.ceil is not None else cfg["ceil"]
    if floor >= ceil:
        raise HTTPException(400, "Floor must be below ceiling")
    cfg["floor"], cfg["ceil"] = floor, ceil
    h.config = cfg
    for f in ("name", "city", "kind"):
        v = getattr(body, f)
        if v is not None:
            setattr(h, f, v)
    db.commit()
    return hotel_out(h)


@router.get("/portfolio")
def portfolio(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = []
    for h in visible_hotels(user, db):
        rows.append({"hotel": hotel_out(h), "summary": views.summary(load_model(db, h))})
    return {"business_date": get_settings().business_date.isoformat(), "rows": rows}


# --------------------------------------------------------------- per hotel
def model(hid: int, user: User, db: Session) -> tuple[Hotel, HotelModel]:
    h = get_hotel(hid, user, db)
    return h, load_model(db, h)


@router.get("/hotels/{hid}/meta")
def meta(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h, m = model(hid, user, db)
    return {**hotel_out(h), "score": m.cfg["score"], "badges": m.badges(), "business_date": m.today.isoformat(), "data_source": "sample"}


@router.get("/hotels/{hid}/today")
def today(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return views.today(model(hid, user, db)[1])


@router.get("/hotels/{hid}/calendar")
def calendar(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return views.calendar_view(model(hid, user, db)[1])


@router.get("/hotels/{hid}/days/{k}")
def day(hid: int, k: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    out = views.day_detail(model(hid, user, db)[1], k)
    if not out:
        raise HTTPException(404, "Night not found or already in the past")
    return out


def _log(db: Session, hid: int, k: str, frm: int, to: int, user: User, why: str):
    db.add(RateChange(hotel_id=hid, date_key=k, from_rate=frm, to_rate=to, by=user.name, why=why, business_at=business_now()))


def _set_rate(db: Session, hid: int, k: str, rate: int, user: User):
    o = db.scalar(select(RateOverride).where(RateOverride.hotel_id == hid, RateOverride.date_key == k))
    if o:
        o.rate, o.user_id = rate, user.id
    else:
        db.add(RateOverride(hotel_id=hid, date_key=k, rate=rate, user_id=user.id))


@router.post("/hotels/{hid}/days/{k}/rate")
def apply_rate(hid: int, k: str, body: RateIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, PRICE_ROLES, "change prices")
    h, m = model(hid, user, db)
    x = m.by_key.get(k)
    if not x or x["i"] < 0:
        raise HTTPException(404, "Night not found or already in the past")
    if not (m.floor <= body.rate <= m.ceil):
        raise HTTPException(400, f"Rate must be between {inr(m.floor)} and {inr(m.ceil)}")
    _log(db, hid, k, m.rate_of(x), body.rate, user, "Accepted recommendation" if body.rate == x["rec"] else "Manual rate")
    _set_rate(db, hid, k, body.rate, user)
    db.commit()
    return {"message": f"{fmt_d(x['d'])} set to {inr(body.rate)} on all channels"}


@router.post("/hotels/{hid}/rates/apply-recommendations")
def apply_all(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, PRICE_ROLES, "change prices")
    h, m = model(hid, user, db)
    fl = m.flagged30()
    for x in fl:
        _log(db, hid, x["k"], x["cur"], x["rec"], user, "Accepted recommendation")
        _set_rate(db, hid, x["k"], x["rec"], user)
    db.commit()
    return {"applied": len(fl), "message": f"{len(fl)} rates sent to channel manager for {h.name}"}


@router.post("/hotels/{hid}/days/{k}/restriction")
def set_restriction(hid: int, k: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, PRICE_ROLES, "set restrictions")
    h, m = model(hid, user, db)
    x = m.by_key.get(k)
    if not x or x["i"] < 0 or not x["restr"]:
        raise HTTPException(400, "No restriction suggested for this night")
    if not x["restr_applied"]:
        db.add(Restriction(hotel_id=hid, date_key=k, label=x["restr"], user_id=user.id))
        db.commit()
    return {"message": f"{x['restr']} set for {fmt_d(x['d'])}"}


@router.delete("/hotels/{hid}/days/{k}/restriction")
def clear_restriction(hid: int, k: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, PRICE_ROLES, "set restrictions")
    get_hotel(hid, user, db)
    db.execute(delete(Restriction).where(Restriction.hotel_id == hid, Restriction.date_key == k))
    db.commit()
    return {"message": "Restriction removed"}


@router.get("/hotels/{hid}/pace")
def pace(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return views.pace(model(hid, user, db)[1])


@router.get("/hotels/{hid}/compset")
def compset(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return views.compset(model(hid, user, db)[1])


@router.get("/hotels/{hid}/channels")
def channels(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return views.channels(model(hid, user, db)[1])


@router.get("/hotels/{hid}/leak")
def leak(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return views.leak(model(hid, user, db)[1])


@router.get("/hotels/{hid}/group")
def group(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = model(hid, user, db)[1]
    return views.group_calc(m, m.group)


@router.put("/hotels/{hid}/group")
def save_group(hid: int, body: GroupIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    h, m = model(hid, user, db)
    if body.arr not in {x["k"] for x in m.fut}:
        raise HTTPException(400, "Arrival must be a future night")
    g = body.model_dump()
    g["rooms"] = min(g["rooms"], m.cap)
    h.group_quote = g
    db.commit()
    return views.group_calc(m, g)


@router.get("/hotels/{hid}/reports")
def report_list(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    return [{"id": r[0], "title": r[1], "sub": r[2]} for r in REPORTS]


@router.get("/hotels/{hid}/reports/{rep}")
def report(hid: int, rep: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    out = build_report(model(hid, user, db)[1], rep)
    if not out:
        raise HTTPException(404, "Unknown report")
    return out


@router.get("/hotels/{hid}/reputation")
def reputation(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return views.reputation(model(hid, user, db)[1])


@router.post("/hotels/{hid}/reviews/{rid}/approve")
def approve(hid: int, rid: int, body: ReplyIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, REVIEW_ROLES, "reply to reviews")
    get_hotel(hid, user, db)
    r = db.get(Review, rid)
    if not r or r.hotel_id != hid:
        raise HTTPException(404, "Review not found")
    if r.status != "pending":
        raise HTTPException(400, "This review is already answered")
    r.reply, r.status, r.posted_by, r.posted_at = body.reply, "posted", user.name, business_now()
    db.commit()
    return {"message": f"Reply posted on {r.src}", "review": review_out(r)}


@router.get("/hotels/{hid}/ota")
def ota(hid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    get_hotel(hid, user, db)
    groups: dict[str, dict] = {}
    for it in db.scalars(select(OtaItem).where(OtaItem.hotel_id == hid).order_by(OtaItem.id)):
        g = groups.setdefault(it.channel, {"name": it.channel, "score": it.channel_score, "items": []})
        g["items"].append({"id": it.id, "label": it.label, "done": it.done})
    return list(groups.values())


@router.patch("/hotels/{hid}/ota/{item_id}")
def ota_toggle(hid: int, item_id: int, body: OtaPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, REVIEW_ROLES, "update OTA content tasks")
    get_hotel(hid, user, db)
    it = db.get(OtaItem, item_id)
    if not it or it.hotel_id != hid:
        raise HTTPException(404, "Task not found")
    it.done = body.done
    db.commit()
    return {"id": it.id, "done": it.done}
