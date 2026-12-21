"""Shapes every STAAH client returns, and small parsing helpers.

Clients only READ from STAAH. Nothing in this package sends rates, inventory or
bookings back; that comes later through the Partner API update endpoint, on purpose.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Iterator, Protocol


class StaahError(Exception):
    pass


class StaahAuthError(StaahError):
    """Token missing, expired or not allowed. A person has to reconnect."""


@dataclass
class RoomInfo:
    staah_room_id: str
    name: str
    parent: str | None = None  # base room of a package / rate plan room
    priority: int = 0
    count: int | None = None


@dataclass
class ChannelInfo:
    staah_channel_id: str
    name: str
    enabled: bool = True


@dataclass
class AriRow:
    staah_room_id: str
    rate_plan_id: str
    stay_date: date
    rate: float | None = None
    avail: int | None = None
    total_rooms: int | None = None
    min_stay: int | None = None
    max_stay: int | None = None
    cta: bool = False
    ctd: bool = False
    stop_sell: bool = False


@dataclass
class BookingLine:
    staah_room_id: str | None
    arrival: date
    departure: date
    rooms: int = 1


@dataclass
class BookingInfo:
    external_id: str
    status: str  # confirmed | modified | pending | cancelled | no_show | other
    booked_at: datetime
    arrival: date
    departure: date
    rooms: int = 1
    channel_id: str | None = None
    channel_name: str = ""
    channel_ref: str | None = None
    modified_at: datetime | None = None
    total_amount: float | None = None
    currency: str = "INR"
    lines: list[BookingLine] = field(default_factory=list)


@dataclass
class DetailLine:
    staah_room_id: str | None
    rate_plan_id: str | None
    rooms: int
    nightly: list[float]  # per room, one value per night from arrival
    amount: float | None = None


@dataclass
class BookingDetail:
    lines: list[DetailLine]
    room_total: float | None = None
    taxes: float | None = None


class StaahClient(Protocol):
    def room_types(self) -> list[RoomInfo]: ...
    def channels(self) -> list[ChannelInfo]: ...
    def ari(self, start: date, days: int) -> list[AriRow]: ...
    def bookings(self, booked_from: date, booked_to: date) -> Iterator[BookingInfo]: ...
    def booking_detail(self, external_id: str) -> BookingDetail | None: ...
    def close(self) -> None: ...


# ------------------------------------------------------------------ parsing helpers
def pick(d: dict, *names: str, default: Any = None) -> Any:
    """First present, non-empty value among several possible field names (case-insensitive)."""
    if not isinstance(d, dict):
        return default
    low = {str(k).lower(): v for k, v in d.items()}
    for n in names:
        v = d.get(n, low.get(n.lower()))
        if v not in (None, ""):
            return v
    return default


def num(v: Any) -> float | None:
    if v in (None, "", "-"):
        return None
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def integer(v: Any) -> int | None:
    f = num(v)
    return None if f is None else int(round(f))


def flag(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"1", "y", "yes", "true", "on"}


_DT_FORMATS = ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M",
               "%d-%m-%Y %H:%M:%S", "%d/%m/%Y %H:%M:%S", "%d %b %Y %H:%M:%S", "%d %b %Y %I:%M %p", "%Y-%m-%d", "%d-%b-%Y",
               "%d-%m-%Y", "%d/%m/%Y", "%d %b %Y", "%b %d, %Y"]


def parse_dt(v: Any) -> datetime | None:
    if v in (None, ""):
        return None
    s = str(v).strip()
    s = re.sub(r"\.\d+", "", s).replace("Z", "")
    s = re.sub(r"[+-]\d\d:?\d\d$", "", s) if "T" in s else s
    for f in _DT_FORMATS:
        try:
            return datetime.strptime(s, f)
        except ValueError:
            continue
    return None


def parse_d(v: Any) -> date | None:
    dt = parse_dt(v)
    return dt.date() if dt else None


STATUS = {"C": "confirmed", "M": "modified", "P": "pending", "CA": "cancelled", "X": "cancelled",
          "CONFIRMED": "confirmed", "MODIFIED": "modified", "NEW": "confirmed", "CANCELLED": "cancelled", "CANCELED": "cancelled"}


def norm_status(v: Any, no_show: Any = None) -> str:
    if flag(no_show):
        return "no_show"
    return STATUS.get(str(v or "").strip().upper(), "other")


ON_BOOKS = {"confirmed", "modified"}
