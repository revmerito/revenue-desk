import copy
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password
from .config import get_settings
from .engine.core import HotelModel, HotelState
from .hotel_templates import TEMPLATES
from .models import Hotel, Organization, OtaItem, RateChange, RateOverride, Restriction, Review, User


def review_out(r: Review) -> dict:
    return {"id": r.id, "src": r.src, "stars": r.stars, "name": r.guest, "text": r.text, "status": r.status, "flag": r.flag,
            "reply": r.reply, "received_at": r.received_at.isoformat() + "Z", "posted_by": r.posted_by}


def load_model(db: Session, hotel: Hotel) -> HotelModel:
    cfg = dict(hotel.config)
    cfg.update(name=hotel.name, city=hotel.city, kind=hotel.kind)
    hid = hotel.id
    state = HotelState(
        overrides={o.date_key: o.rate for o in db.scalars(select(RateOverride).where(RateOverride.hotel_id == hid))},
        restrictions={r.date_key for r in db.scalars(select(Restriction).where(Restriction.hotel_id == hid))},
        log=[{"when": c.business_at, "k": c.date_key, "from": c.from_rate, "to": c.to_rate, "by": c.by, "why": c.why}
             for c in db.scalars(select(RateChange).where(RateChange.hotel_id == hid).order_by(RateChange.id.desc()))],
        group=hotel.group_quote,
        reviews=[review_out(r) for r in db.scalars(select(Review).where(Review.hotel_id == hid).order_by(Review.received_at.desc()))],
    )
    return HotelModel(cfg, get_settings().business_date, state)


def business_now() -> datetime:
    """Business date with the wall-clock time, the way the MVP stamped its rate log."""
    return datetime.combine(get_settings().business_date, datetime.now().time().replace(second=0, microsecond=0))


def create_hotel(db: Session, org: Organization, template: str, name: str | None = None, city: str | None = None, new_seed: bool = False) -> Hotel:
    t = copy.deepcopy(TEMPLATES[template])
    if new_seed:
        t["seed"] = random.randint(1000, 99_999_999)
    reviews, ota = t.pop("reviews"), t.pop("ota")
    hotel = Hotel(org_id=org.id, name=name or t["name"], city=city or t["city"], kind=t["kind"], template=template, config=t)
    db.add(hotel)
    db.flush()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for r in reviews:
        db.add(Review(hotel_id=hotel.id, src=r["src"], stars=r["stars"], guest=r["name"], text=r["text"], status=r["status"],
                      flag=r.get("flag"), reply=r["reply"], received_at=now - timedelta(minutes=r["mins"])))
    for o in ota:
        for pos, (label, done) in enumerate(o["items"]):
            db.add(OtaItem(hotel_id=hotel.id, channel=o["n"], channel_score=o["score"], position=pos, label=label, done=done))
    return hotel


def create_org_with_admin(db: Session, org_name: str, name: str, email: str, password: str, sample_hotels: bool = True) -> User:
    org = Organization(name=org_name)
    db.add(org)
    db.flush()
    user = User(org_id=org.id, email=email.lower(), name=name, password_hash=hash_password(password), role="admin", hotel_ids=[])
    db.add(user)
    if sample_hotels:
        for key in TEMPLATES:
            create_hotel(db, org, key)
    db.flush()
    return user


DEMO_EMAIL = "demo@revenuedesk.app"
DEMO_PASSWORD = "demo1234"


def seed_demo(db: Session):
    if db.scalar(select(User).where(User.email == DEMO_EMAIL)):
        return
    admin = create_org_with_admin(db, "Demo Hotels Group", "Revenue manager", DEMO_EMAIL, DEMO_PASSWORD)
    first = db.scalars(select(Hotel).where(Hotel.org_id == admin.org_id).order_by(Hotel.id)).first()
    db.add(User(org_id=admin.org_id, email="owner@revenuedesk.app", name="Aravali owner", password_hash=hash_password(DEMO_PASSWORD),
                role="owner", hotel_ids=[first.id]))
    db.commit()
