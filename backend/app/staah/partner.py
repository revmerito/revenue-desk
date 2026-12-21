"""STAAH Third Party Partner API (the production path).

Built from the documentation inside STAAH Max (/hotel/partner-api-access): client ID +
secret → access token (30 min, extended on use), `Authorization: Bearer`, calls only
from approved IPs. The endpoint URLs appear on that page once STAAH enables it for us,
so they are settings (RD_STAAH_PARTNER_*) and this client refuses to run without them.
Field names follow the documentation; check them against the first real response.
"""

from __future__ import annotations

import time
from datetime import date, timedelta
from typing import Any, Iterator

import httpx

from .base import (AriRow, BookingDetail, BookingInfo, BookingLine, ChannelInfo, DetailLine, RoomInfo, StaahAuthError,
                   StaahError, flag, integer, norm_status, num, parse_d, parse_dt, pick)


class StaahPartnerClient:
    def __init__(self, base: str, token_path: str, ari_path: str, bookings_path: str, client_id: str, client_secret: str,
                 pause: float = 0.6, max_days_per_call: int = 30, http: httpx.Client | None = None):
        if not (base and token_path and ari_path and bookings_path):
            raise StaahError("Partner API endpoints are not configured yet (RD_STAAH_PARTNER_BASE and paths). "
                             "STAAH shows them on the Third Party Partner API page once it is enabled.")
        self.base = base.rstrip("/")
        self.paths = {"token": token_path, "ari": ari_path, "bookings": bookings_path}
        self.client_id, self.client_secret = client_id, client_secret
        self.pause, self.max_days = pause, max_days_per_call
        self.http = http or httpx.Client(timeout=40)
        self.calls = 0
        self._token: str | None = None
        self._token_until = 0.0
        self._rooms: dict[str, RoomInfo] = {}
        self._details: dict[str, BookingDetail] = {}

    def close(self):
        self.http.close()

    def _url(self, k: str) -> str:
        p = self.paths[k]
        return p if p.startswith("http") else f"{self.base}/{p.lstrip('/')}"

    def _token_now(self) -> str:
        # The token lives 30 minutes and is extended on use; refresh a little early.
        if self._token and time.time() < self._token_until:
            return self._token
        r = self.http.post(self._url("token"), json={"client_id": self.client_id, "client_secret": self.client_secret},
                           headers={"Accept": "application/json"})
        self.calls += 1
        if r.status_code in (401, 403):
            raise StaahAuthError(f"Partner API refused the credentials ({r.status_code}): wrong secret, IP not approved or API not enabled.")
        if r.status_code >= 400:
            raise StaahError(f"Partner API token call returned {r.status_code}")
        j = r.json()
        d = j.get("data", j) if isinstance(j, dict) else {}
        tok = pick(d, "access_token", "token")
        if not tok:
            raise StaahError("Partner API token answer had no access_token")
        self._token = str(tok)
        self._token_until = time.time() + max(60, (integer(pick(d, "expires_in")) or 1800) - 120)
        return self._token

    def _call(self, k: str, body: dict) -> Any:
        if self.calls:
            time.sleep(self.pause)
        tok = self._token_now()
        self.calls += 1
        r = self.http.post(self._url(k), json=body, headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
        if r.status_code == 401:
            self._token = None
            raise StaahAuthError("Partner API token expired or missing")
        if r.status_code == 403:
            raise StaahAuthError("Partner API: IP not approved, feature not enabled, or no permission")
        if r.status_code == 429:
            raise StaahError("Partner API rate limit hit; retry later")
        if r.status_code >= 400:
            raise StaahError(f"Partner API returned {r.status_code}: {r.text[:200]}")
        return r.json()

    # -------------------------------------------------------------- ARI read
    def ari(self, start: date, days: int) -> list[AriRow]:
        out: list[AriRow] = []
        d, end = start, start + timedelta(days=days)
        while d < end:
            e = min(end, d + timedelta(days=self.max_days)) - timedelta(days=1)
            j = self._call("ari", {"start_date": d.isoformat(), "end_date": e.isoformat(), "type": ["rate", "availability", "restrictions"]})
            out.extend(self._parse_ari(j))
            d = e + timedelta(days=1)
        return out

    def _parse_ari(self, j: Any) -> list[AriRow]:
        data = j.get("data", j) if isinstance(j, dict) else j
        rooms = pick(data, "rooms", default=data) if isinstance(data, dict) else data
        out = []
        for rm in rooms if isinstance(rooms, list) else []:
            rid = str(pick(rm, "room_id", "id", default=""))
            if not rid:
                continue
            parent = pick(rm, "parent_room_id")
            self._rooms[rid] = RoomInfo(rid, str(pick(rm, "room_name", "name", default=f"Room {rid}")),
                                        str(parent) if parent not in (None, 0, "0", "") else None)
            plan = str(pick(rm, "rate_code_id", default=""))
            for day in pick(rm, "dates", "days", "inventory", default=[]) or []:
                sd = parse_d(pick(day, "date", "stay_date"))
                if not sd:
                    continue
                out.append(AriRow(rid, plan, sd, rate=num(pick(day, "rate")), avail=integer(pick(day, "availability")),
                                  min_stay=integer(pick(day, "min_stay")), max_stay=integer(pick(day, "max_stay")),
                                  cta=flag(pick(day, "cta", default=False)), ctd=flag(pick(day, "ctd", default=False)),
                                  stop_sell=flag(pick(day, "stop_sell", default=False))))
        return out

    # -------------------------------------------------------------- setup (derived from the ARI answer)
    def room_types(self) -> list[RoomInfo]:
        if not self._rooms:
            today = date.today()
            self.ari(today, 1)
        return list(self._rooms.values())

    def channels(self) -> list[ChannelInfo]:
        # The Partner API documentation lists no channel endpoint; channels appear from bookings.
        return []

    # -------------------------------------------------------------- bookings
    def bookings(self, booked_from: date, booked_to: date) -> Iterator[BookingInfo]:
        page = 1
        while True:
            j = self._call("bookings", {"start_datetime": f"{booked_from.isoformat()} 00:00:00", "end_datetime": f"{booked_to.isoformat()} 23:59:59",
                                        "date_type": "booking", "sort_order": "asc", "page": page, "limit": 100})
            data = j.get("data", j) if isinstance(j, dict) else j
            items = pick(data, "reservations", "bookings", default=data) if isinstance(data, dict) else data
            for b in items if isinstance(items, list) else []:
                bi = self._parse_booking(b)
                if bi:
                    yield bi
            links = pick(j, "links", default={}) if isinstance(j, dict) else {}
            if not flag(pick(links, "has_more_pages", default=False)):
                return
            page += 1

    def _parse_booking(self, b: dict) -> BookingInfo | None:
        bid = pick(b, "booking_id", "reservation_id", "id")
        arr, dep = parse_d(pick(b, "arrival_date", "checkin", "check_in")), parse_d(pick(b, "departure_date", "checkout", "check_out"))
        booked = parse_dt(pick(b, "booked_at", "booking_date", "created_at"))
        if not (bid and arr and dep and booked):
            return None
        lines, details = [], []
        for rm in pick(b, "rooms", default=[]) or []:
            rid = pick(rm, "room_id")
            n = integer(pick(rm, "quantity", "rooms")) or 1
            lines.append(BookingLine(str(rid) if rid is not None else None, arr, dep, n))
            nightly = [num(pick(p, "rate", "amount")) or 0 for p in pick(rm, "prices", "daily_rates", default=[]) or []]
            if nightly:
                details.append(DetailLine(str(rid) if rid is not None else None, str(pick(rm, "rate_code_id", default="")) or None, n, nightly))
        bi = BookingInfo(external_id=str(bid), status=norm_status(pick(b, "status")), booked_at=booked,
                         modified_at=parse_dt(pick(b, "modified_at", "updated_at")), arrival=arr, departure=dep,
                         rooms=sum(x.rooms for x in lines) or 1, channel_id=str(pick(b, "channel_id", default="")) or None,
                         channel_name=str(pick(b, "channel_name", "channel", default="")),
                         channel_ref=str(pick(b, "channel_booking_id", default="")) or None,
                         total_amount=num(pick(b, "total_amount", "amount")), currency=str(pick(b, "currency", default="INR"))[:3],
                         lines=lines or [BookingLine(None, arr, dep, 1)])
        if details:
            self._details[bi.external_id] = BookingDetail(details)
        return bi

    def booking_detail(self, external_id: str) -> BookingDetail | None:
        # Day-wise prices come inside the booking pull; no separate call.
        return self._details.get(external_id)
