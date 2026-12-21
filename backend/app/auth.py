from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Hotel, User

ROLES = {
    "admin": "Admin",
    "revenue_manager": "Revenue manager",
    "gm": "General manager",
    "owner": "Owner",
    "front_office": "Front office manager",
}
ALL_HOTELS_ROLES = {"admin", "revenue_manager"}
PRICE_ROLES = {"admin", "revenue_manager", "gm"}
REVIEW_ROLES = {"admin", "revenue_manager", "gm", "front_office"}
SETTINGS_ROLES = {"admin", "revenue_manager"}

_bearer = HTTPBearer(auto_error=False)


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except ValueError:
        return False


def make_token(user: User) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.jwt_expire_minutes)
    return jwt.encode({"sub": str(user.id), "org": user.org_id, "exp": exp}, s.jwt_secret, algorithm="HS256")


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    try:
        payload = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired, sign in again")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found")
    return user


def can_see_hotel(user: User, hotel: Hotel) -> bool:
    if hotel.org_id != user.org_id:
        return False
    return user.role in ALL_HOTELS_ROLES or hotel.id in (user.hotel_ids or [])


def require(user: User, roles: set[str], what: str):
    if user.role not in roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, f"Your role ({ROLES.get(user.role, user.role)}) cannot {what}")


def permissions(user: User) -> dict:
    return {"price": user.role in PRICE_ROLES, "reviews": user.role in REVIEW_ROLES,
            "settings": user.role in SETTINGS_ROLES, "team": user.role == "admin", "all_hotels": user.role in ALL_HOTELS_ROLES}
