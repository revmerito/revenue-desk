from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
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
    kind: Mapped[str] = mapped_column(String(200), default="")
    timezone: Mapped[str] = mapped_column(String(60), default="Asia/Kolkata")
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    # Price limits every recommendation respects; empty until set
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ceiling: Mapped[int | None] = mapped_column(Integer, nullable=True)
    staah_max_id: Mapped[str | None] = mapped_column(String(40), nullable=True)  # e.g. 7374, used in API paths
    staah_property_id: Mapped[str | None] = mapped_column(String(40), nullable=True)  # e.g. 778, shown in STAAH
    # the encrypted "propid" header STAAH needs per property; one group login + this per hotel = all properties
    staah_propid: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    org: Mapped[Organization] = relationship(back_populates="hotels")


class RoomType(Base):
    """Room types from the channel manager. A package / rate plan room has a parent."""

    __tablename__ = "room_types"
    __table_args__ = (UniqueConstraint("hotel_id", "staah_room_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    staah_room_id: Mapped[str] = mapped_column(String(40))
    parent_staah_room_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    # Physical rooms of this type. From STAAH inventory, editable in settings.
    count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Channel(Base):
    __tablename__ = "channels"
    __table_args__ = (UniqueConstraint("hotel_id", "staah_channel_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    staah_channel_id: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # Contract commission, e.g. 0.18. Empty until the hotel enters it (STAAH bookings rarely carry it).
    commission_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    # 18% GST is charged on OTA commission; hotels in the no-ITC slab cannot claim it back.
    gst_on_commission: Mapped[bool] = mapped_column(Boolean, default=True)


class StaahSession(Base):
    """One STAAH login for the whole group (organization). Its token is shared by every hotel;
    each hotel adds its own propid. For the Partner API this holds the group client ID/secret."""

    __tablename__ = "staah_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), unique=True)
    mode: Mapped[str] = mapped_column(String(20))  # web (login token) | partner (client id/secret)
    secret: Mapped[str] = mapped_column(Text)  # encrypted: web -> {token, ...}; partner -> {client_id, client_secret}
    status: Mapped[str] = mapped_column(String(20), default="new")  # new | ok | error | expired
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    saved_by: Mapped[str] = mapped_column(String(200), default="")


class StaahConnection(Base):
    __tablename__ = "staah_connections"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), unique=True)
    mode: Mapped[str] = mapped_column(String(20))  # web (pasted session, tests) | partner (Third Party Partner API)
    # Encrypted JSON: web → token, property_auth_key; partner → client_id, client_secret
    secret: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="new")  # new | ok | error | expired
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    saved_by: Mapped[str] = mapped_column(String(200), default="")
    last_setup_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_ari_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_bookings_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Bookings were pulled for booking dates from this day on (history depth)
    history_from: Mapped[date | None] = mapped_column(Date, nullable=True)


class SyncRun(Base):
    __tablename__ = "sync_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))  # setup | ari | bookings | history | snapshot
    started_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="running")  # running | ok | error
    calls: Mapped[int] = mapped_column(Integer, default=0)
    rows: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)


class AriDay(Base):
    """What is loaded in the channel manager for one room / rate plan and night."""

    __tablename__ = "ari_days"
    __table_args__ = (UniqueConstraint("hotel_id", "staah_room_id", "rate_plan_id", "stay_date"),
                      Index("ix_ari_hotel_date", "hotel_id", "stay_date"))
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"))
    staah_room_id: Mapped[str] = mapped_column(String(40))
    rate_plan_id: Mapped[str] = mapped_column(String(40), default="")  # "" = the room's base rate
    stay_date: Mapped[date] = mapped_column(Date)
    rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    avail: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_rooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    min_stay: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_stay: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cta: Mapped[bool] = mapped_column(Boolean, default=False)
    ctd: Mapped[bool] = mapped_column(Boolean, default=False)
    stop_sell: Mapped[bool] = mapped_column(Boolean, default=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class Reservation(Base):
    """One booking. No guest name, phone, email or card is stored."""

    __tablename__ = "reservations"
    __table_args__ = (UniqueConstraint("hotel_id", "source", "external_id"),
                      Index("ix_res_hotel_arrival", "hotel_id", "arrival"))
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"))
    source: Mapped[str] = mapped_column(String(20), default="staah")  # staah | manual | import
    external_id: Mapped[str] = mapped_column(String(60))
    channel_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    channel_name: Mapped[str] = mapped_column(String(200), default="")
    channel_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    booked_at: Mapped[datetime] = mapped_column(DateTime)
    modified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    arrival: Mapped[date] = mapped_column(Date)
    departure: Mapped[date] = mapped_column(Date)
    rooms: Mapped[int] = mapped_column(Integer, default=1)
    total_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    status: Mapped[str] = mapped_column(String(20))  # confirmed | modified | pending | cancelled | no_show
    # True once nightly revenue comes from the booking detail (day-wise rates), not an even split
    detail_synced: Mapped[bool] = mapped_column(Boolean, default=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    nights: Mapped[list["ReservationNight"]] = relationship(back_populates="reservation", cascade="all, delete-orphan")


class ReservationNight(Base):
    __tablename__ = "reservation_nights"
    __table_args__ = (Index("ix_night_hotel_date", "hotel_id", "stay_date"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    reservation_id: Mapped[int] = mapped_column(ForeignKey("reservations.id", ondelete="CASCADE"), index=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"))
    stay_date: Mapped[date] = mapped_column(Date)
    staah_room_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    rooms: Mapped[int] = mapped_column(Integer, default=1)
    revenue: Mapped[float] = mapped_column(Float, default=0)  # room revenue for these rooms on this night
    reservation: Mapped[Reservation] = relationship(back_populates="nights")


class OtbSnapshot(Base):
    """On the books for each future night, frozen once a day."""

    __tablename__ = "otb_snapshots"
    __table_args__ = (UniqueConstraint("hotel_id", "snapshot_date", "stay_date"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    snapshot_date: Mapped[date] = mapped_column(Date)
    stay_date: Mapped[date] = mapped_column(Date)
    rooms: Mapped[int] = mapped_column(Integer)
    revenue: Mapped[float] = mapped_column(Float)


class Budget(Base):
    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("hotel_id", "month"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    month: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    occ: Mapped[float | None] = mapped_column(Float, nullable=True)  # 0..1
    adr: Mapped[float | None] = mapped_column(Float, nullable=True)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)
    impact: Mapped[str] = mapped_column(String(10), default="med")  # low | med | high


class Competitor(Base):
    __tablename__ = "competitors"
    id: Mapped[int] = mapped_column(primary_key=True)
    hotel_id: Mapped[int] = mapped_column(ForeignKey("hotels.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    mmt_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    agoda_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    org_id: Mapped[int] = mapped_column(ForeignKey("organizations.id"), index=True)
    hotel_id: Mapped[int | None] = mapped_column(ForeignKey("hotels.id", ondelete="SET NULL"), nullable=True)
    user_name: Mapped[str] = mapped_column(String(200))
    action: Mapped[str] = mapped_column(String(80))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    at: Mapped[datetime] = mapped_column(DateTime, default=_now)
