from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    users: Mapped[list["User"]] = relationship(back_populates="org")
    hotels: Mapped[list["Hotel"]] = relationship(back_populates="org")


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(40))
    # Hotels this user may open. Ignored for roles that see the whole portfolio.
    hotel_ids: Mapped[list] = mapped_column(JSON, default=list)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    org: Mapped[Organization] = relationship(back_populates="users")


class Hotel(Base):
    __tablename__ = "hotels"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(200))
    template: Mapped[str] = mapped_column(String(40))
    # Room types, compset, channels, budget, events, floor/ceiling... (see hotel_templates.py)
    config: Mapped[dict] = mapped_column(JSON)
    group_quote: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    org: Mapped[Organization] = relationship(back_populates="hotels")


class RateOverride(Base):
    """A BAR that a user applied for one night (pushed to all channels)."""

    __tablename__ = "rate_overrides"
    __table_args__ = (UniqueConstraint("hotel_id", "date_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    date_key: Mapped[str] = mapped_column(String(10))
    rate: Mapped[int] = mapped_column(Integer)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Restriction(Base):
    __tablename__ = "restrictions"
    __table_args__ = (UniqueConstraint("hotel_id", "date_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    date_key: Mapped[str] = mapped_column(String(10))
    label: Mapped[str] = mapped_column(String(100))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class RateChange(Base):
    """Audit log: every price change, who made it and why."""

    __tablename__ = "rate_changes"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    date_key: Mapped[str] = mapped_column(String(10))
    from_rate: Mapped[int] = mapped_column(Integer)
    to_rate: Mapped[int] = mapped_column(Integer)
    by: Mapped[str] = mapped_column(String(200))
    why: Mapped[str] = mapped_column(String(200))
    business_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    src: Mapped[str] = mapped_column(String(60))
    stars: Mapped[int] = mapped_column(Integer)
    guest: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))  # auto | pending | posted
    flag: Mapped[str | None] = mapped_column(String(100), nullable=True)
    reply: Mapped[str] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime)
    posted_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class OtaItem(Base):
    __tablename__ = "ota_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(100))
    channel_score: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(300))
    done: Mapped[bool] = mapped_column(Boolean, default=False)
