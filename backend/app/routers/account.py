from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import ROLES, current_user, hash_password, make_token, permissions, require, verify_password
from ..config import get_settings
from ..db import get_db
from ..models import Hotel, User
from ..schemas import LoginIn, MemberIn, MemberPatch, SignupIn
from ..services import create_org_with_admin

router = APIRouter(prefix="/api")


def user_out(u: User) -> dict:
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role, "role_label": ROLES.get(u.role, u.role),
            "hotel_ids": u.hotel_ids or [], "is_active": u.is_active, "org": {"id": u.org.id, "name": u.org.name},
            "can": permissions(u)}


def session_out(u: User) -> dict:
    return {"token": make_token(u), "user": user_out(u)}


@router.post("/auth/signup")
def signup(body: SignupIn, db: Session = Depends(get_db)):
    if not get_settings().allow_signup:
        raise HTTPException(403, "Sign-up is closed. Ask your admin for an account.")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "An account with this email already exists")
    user = create_org_with_admin(db, body.org_name, body.name, body.email, body.password)
    db.commit()
    return session_out(user)


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return session_out(user)


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.get("/roles")
def roles():
    return [{"id": k, "label": v} for k, v in ROLES.items()]


# ------------------------------------------------------------------ team
def _check_hotels(db: Session, user: User, ids: list[int]):
    own = {h.id for h in db.scalars(select(Hotel).where(Hotel.org_id == user.org_id))}
    bad = [i for i in ids if i not in own]
    if bad:
        raise HTTPException(400, f"Unknown hotel ids: {bad}")


@router.get("/team")
def team(user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, {"admin"}, "manage the team")
    return [user_out(u) for u in db.scalars(select(User).where(User.org_id == user.org_id).order_by(User.id))]


@router.post("/team")
def add_member(body: MemberIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, {"admin"}, "manage the team")
    if body.role not in ROLES:
        raise HTTPException(400, "Unknown role")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "An account with this email already exists")
    _check_hotels(db, user, body.hotel_ids)
    u = User(org_id=user.org_id, email=body.email.lower(), name=body.name, password_hash=hash_password(body.password), role=body.role, hotel_ids=body.hotel_ids)
    db.add(u)
    db.commit()
    db.refresh(u)
    return user_out(u)


@router.patch("/team/{uid}")
def edit_member(uid: int, body: MemberPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    require(user, {"admin"}, "manage the team")
    u = db.get(User, uid)
    if not u or u.org_id != user.org_id:
        raise HTTPException(404, "Member not found")
    if u.id == user.id and (body.role not in (None, "admin") or body.is_active is False):
        raise HTTPException(400, "You cannot remove your own admin access")
    if body.role is not None:
        if body.role not in ROLES:
            raise HTTPException(400, "Unknown role")
        u.role = body.role
    if body.hotel_ids is not None:
        _check_hotels(db, user, body.hotel_ids)
        u.hotel_ids = body.hotel_ids
    if body.name is not None:
        u.name = body.name
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.password:
        u.password_hash = hash_password(body.password)
    db.commit()
    return user_out(u)
