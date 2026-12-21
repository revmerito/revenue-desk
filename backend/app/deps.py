from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import can_see_hotel
from .models import AuditLog, Hotel, User


def get_hotel(hid: int, user: User, db: Session) -> Hotel:
    h = db.get(Hotel, hid)
    if not h or not can_see_hotel(user, h):
        raise HTTPException(404, "Hotel not found")
    return h


def visible_hotels(user: User, db: Session) -> list[Hotel]:
    return [h for h in db.scalars(select(Hotel).where(Hotel.org_id == user.org_id).order_by(Hotel.id)) if can_see_hotel(user, h)]


def audit(db: Session, user: User, action: str, hotel: Hotel | None = None, **detail):
    db.add(AuditLog(org_id=user.org_id, hotel_id=hotel.id if hotel else None, user_name=user.name, action=action, detail=detail))
