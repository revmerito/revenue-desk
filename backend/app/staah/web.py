"""STAAH Max web-app endpoints with a session token pasted by a person.

For short internal tests only, until STAAH enables the Third Party Partner API:
the web login needs password + OTP + reCAPTCHA, so this client can never log in
by itself and stops working when the session ends. Every call here is a read.
Request bodies copy what the web app sends (see STAAH_API_MAP.md, kept out of git).
"""

from __future__ import annotations

import re
import time
from datetime import date, timedelta
from typing import Any, Iterator

import httpx

from .base import (AriRow, BookingDetail, BookingInfo, BookingLine, ChannelInfo, DetailLine, RoomInfo, StaahAuthError,
                   StaahError, flag, integer, norm_status, num, parse_d, parse_dt, pick)

ARI_DAYS_PER_CALL = 14


class StaahWebClient:
    def __init__(self, base: str, max_id: str, token: str, propid: str, property_auth_key: str | None = None,
                 pause: float = 0.6, http: httpx.Client | None = None):
        self.base = base.rstrip("/")
        self.max_id = str(max_id)
        self.pause = pause
        self.calls = 0
        auth = token if token.lower().startswith("bearer ") else f"Bearer {token}"
        self.http = http or httpx.Client(timeout=40)
        # propid is the encrypted property id the web app sends (not the plain Max ID); propertyAuthKey is not on every call
        self.headers = {"Authorization": auth, "propid": propid, "Content-Type": "application/json",
                        "Accept": "application/json, text/plain, */*", "X-Requested-With": "XMLHttpRequest",
                        "Origin": "https://v2.staah.net", "Referer": "https://v2.staah.net/"}
        if property_auth_key:
            self.headers["propertyAuthKey"] = property_auth_key

    def close(self):
        self.http.close()

    # -------------------------------------------------------------- transport
    def _post(self, path: str, body: dict) -> Any:
        if self.calls:
            time.sleep(self.pause)
        self.calls += 1
        try:
            r = self.http.post(f"{self.base}{path}", json=body, headers=self.headers)
        except httpx.HTTPError as e:
            raise StaahError(f"STAAH did not answer: {e.__class__.__name__}") from e
        if r.status_code in (401, 403, 419):
            raise StaahAuthError(f"STAAH refused the session ({r.status_code}). Log in to STAAH again and paste a fresh token.")
        if r.status_code >= 400:
            raise StaahError(f"STAAH returned {r.status_code} for {path}")
        try:
            j = r.json()
        except ValueError as e:
            raise StaahError(f"STAAH sent a non-JSON answer for {path}") from e
        if isinstance(j, dict) and str(j.get("status", "")).lower() in {"unauthorized", "unauthenticated"}:
            raise StaahAuthError("STAAH session expired. Log in again and paste a fresh token.")
        return j

    def _passthrough(self, body: dict) -> Any:
        return self._post(f"/properties/{self.max_id}/legacy/passthrough", body)

    @staticmethod
    def _data(j: Any) -> Any:
        if isinstance(j, dict) and "data" in j and isinstance(j["data"], (dict, list)):
            return j["data"]
        return j

    @staticmethod
    def _items(j: Any) -> list:
        d = StaahWebClient._data(j)
        if isinstance(d, dict):
            d = d.get("items", d.get("data", []))
        if isinstance(d, dict):
            d = list(d.values())
        return d if isinstance(d, list) else []

    # -------------------------------------------------------------- setup
    def room_types(self) -> list[RoomInfo]:
        out = []
        for it in self._items(self._post(f"/properties/{self.max_id}/report-filters/rooms", {})):
            rid = pick(it, "id", "room_id", "roomId")
            if rid is None:
                continue
            parent = pick(it, "parent_room_type_id", "parent_room_id", "parentRoomId")
            out.append(RoomInfo(str(rid), str(pick(it, "name", "room_name", default=f"Room {rid}")),
                                str(parent) if parent not in (None, 0, "0") else None, integer(pick(it, "priority")) or 0))
        return out

    def channels(self) -> list[ChannelInfo]:
        out = []
        for it in self._items(self._post(f"/properties/{self.max_id}/channels", {"include_mapping_summary": True})):
            cid = pick(it, "id", "channel_id", "channelId")
            if cid is None:
                continue
            en = pick(it, "enabled", "is_enabled", "status", default=True)
            out.append(ChannelInfo(str(cid), str(pick(it, "display_name", "name", default=f"Channel {cid}")), flag(en) if not isinstance(en, bool) else en))
        return out

    # -------------------------------------------------------------- rates, inventory, restrictions
    def ari(self, start: date, days: int) -> list[AriRow]:
        rows: dict[tuple, AriRow] = {}
        d = start
        end = start + timedelta(days=days)
        while d < end:
            body = {"module": "availabilityandrates", "mode": "getavailablity", "startdate": d.isoformat(),
                    "property_startdate": start.isoformat(), "fromdeals": "yes", "rmdata": "", "tagarray": "",
                    "readOnly": "Y", "dynamicRate": "N", "manualRooms": []}
            for r in parse_ari(self._data(self._passthrough(body))):
                if start <= r.stay_date < end:
                    rows[(r.staah_room_id, r.rate_plan_id, r.stay_date)] = r
            d += timedelta(days=ARI_DAYS_PER_CALL)
        return list(rows.values())

    # -------------------------------------------------------------- bookings
    def bookings(self, booked_from: date, booked_to: date) -> Iterator[BookingInfo]:
        page = 1
        while True:
            body = {"module": "bookings", "Action": "createSessionForBookings", "mode": "listdata", "searchchoice": "bookingdate",
                    "searchBy": "All", "status": ["C", "M", "P", "CA", "D", "R"], "source": "All",
                    "datefrom1": booked_from.strftime("%d-%b-%Y"), "dateto1": booked_to.strftime("%d-%b-%Y"),
                    "channel_flag": "Y", "roomtypes": [""], "PageNo": page,
                    "bookingId": "", "guestName": "", "promocode": ""}
            data = self._data(self._passthrough(body))
            if not isinstance(data, dict):
                return
            yield from parse_bookings(data)
            pages = integer(pick(data, "totProductPage", "totalPages")) or 1
            if page >= pages:
                return
            page += 1

    def booking_detail(self, external_id: str) -> BookingDetail | None:
        j = self._passthrough({"module": "booking_details_new", "mode": "getPropertyBookingDetails", "bookingsId": external_id})
        return parse_detail(self._data(j))


# ================================================================== parsers (pure, unit-tested)
_DATE_KEY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _room_key(k: str) -> tuple[str, str] | None:
    m = re.fullmatch(r"_(\d+)", k)
    if m:
        return m.group(1), ""
    m = re.fullmatch(r"(\d+)_(\d+)", k)
    if m:
        return m.group(1), m.group(2)
    return None


def _day_entries(v: Any) -> Iterator[tuple[date, dict]]:
    if isinstance(v, dict):
        for k, e in v.items():
            if isinstance(e, dict):
                d = parse_d(k) if _DATE_KEY.match(str(k)) else parse_d(pick(e, "date", "Date", "dt", "stay_date"))
                if d:
                    yield d, e
    elif isinstance(v, list):
        for e in v:
            if isinstance(e, dict):
                d = parse_d(pick(e, "date", "Date", "dt", "stay_date"))
                if d:
                    yield d, e


def room_row_info(s: str) -> dict:
    """`Deluxe::0::undefined::EP::::64` → name, parent, meal plan, rooms."""
    p = str(s).split("::")
    return {"name": p[0] if p else "", "parent": p[1] if len(p) > 1 and p[1] not in ("", "0", "undefined") else None,
            "meal": p[3] if len(p) > 3 else None, "count": integer(p[-1]) if len(p) > 1 else None}


def parse_ari(data: Any) -> list[AriRow]:
    deals = pick(data, "deals_data", default=data) if isinstance(data, dict) else {}
    if not isinstance(deals, dict):
        return []
    caps = {}
    row = deals.get("row") or (data.get("row") if isinstance(data, dict) else None)
    if isinstance(row, dict):
        for k, s in row.items():
            rk = _room_key(str(k))
            if rk and isinstance(s, str):
                caps[rk] = room_row_info(s).get("count")
    out = []
    for k, v in deals.items():
        rk = _room_key(str(k))
        if not rk:
            continue
        for d, e in _day_entries(v):
            out.append(AriRow(
                staah_room_id=rk[0], rate_plan_id=rk[1], stay_date=d,
                rate=num(pick(e, "rate", "Rate", "price")),
                avail=integer(pick(e, "avail", "availability", "Availability")),
                total_rooms=integer(pick(e, "totalRooms", "total_rooms")) or caps.get(rk),
                min_stay=integer(pick(e, "minStay", "min_stay")), max_stay=integer(pick(e, "maxStay", "max_stay")),
                cta=flag(pick(e, "closeForArrival", "cta", default=False)), ctd=flag(pick(e, "closeForDeparture", "ctd", default=False)),
                stop_sell=flag(pick(e, "stopSell", "stop_sell", default=False))))
    return out


def ari_room_names(data: Any) -> dict[str, dict]:
    """Room names and counts from the `row` block of the rates screen (base rooms only)."""
    deals = pick(data, "deals_data", default=data) if isinstance(data, dict) else {}
    row = deals.get("row") if isinstance(deals, dict) else None
    out = {}
    if isinstance(row, dict):
        for k, s in row.items():
            rk = _room_key(str(k))
            if rk and not rk[1] and isinstance(s, str):
                out[rk[0]] = room_row_info(s)
    return out


def _lines(v: Any) -> list[dict]:
    if isinstance(v, dict):
        v = list(v.values())
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def parse_bookings(data: dict) -> list[BookingInfo]:
    gb = data.get("GetBookings") or {}
    items = gb.items() if isinstance(gb, dict) else ((pick(b, "bookingsId", "bm_bookingsId"), b) for b in gb if isinstance(b, dict))
    rtarr = data.get("Roomtypearr") or {}
    channames = {}
    for c in _lines(data.get("channeldata")):
        cid = pick(c, "id", "channelId", "channel_id")
        if cid is not None:
            channames[str(cid)] = str(pick(c, "name", "channelName", default=""))
    out = []
    for key, b in items:
        if not isinstance(b, dict):
            continue
        bid = str(pick(b, "bm_bookingsId", "bookingsId", default=key))
        arr, dep = parse_d(pick(b, "bm_bookings_checkIn", "checkIn")), parse_d(pick(b, "bm_bookings_checkOut", "checkOut"))
        booked = parse_dt(pick(b, "bm_createDate", "createDate"))
        if not (bid and arr and dep and booked):
            continue
        lines = []
        for ln in _lines(rtarr.get(bid) if isinstance(rtarr, dict) else None):
            la = parse_d(pick(ln, "checkIn", "check_in", "checkin", "bm_bookings_checkIn")) or arr
            ld = parse_d(pick(ln, "checkOut", "check_out", "checkout", "bm_bookings_checkOut")) or dep
            rid = pick(ln, "roomId", "room_id", "roomid")
            lines.append(BookingLine(str(rid) if rid is not None else None, la, ld, integer(pick(ln, "rooms", "noofrooms", "room_count")) or 1))
        if not lines:
            room_ids = [x for x in str(pick(b, "bm_roomId", default="")).split("|") if x.strip()]
            counts = [integer(x) or 1 for x in str(pick(b, "bm_rooms", default="1")).split("|") if x.strip()]
            for i, rid in enumerate(room_ids or [None]):
                lines.append(BookingLine(rid.strip() if rid else None, arr, dep, counts[i] if i < len(counts) else 1))
        cid = pick(b, "bm_channelId", "channelId")
        out.append(BookingInfo(
            external_id=bid, status=norm_status(pick(b, "bm_status", "status"), pick(b, "bm_is_no_show", "no_show_flag")),
            booked_at=booked, modified_at=parse_dt(pick(b, "bm_lastupdated", "lastupdated")),
            arrival=arr, departure=dep, rooms=sum(ln.rooms for ln in lines),
            channel_id=str(cid) if cid is not None else None,
            channel_name=str(pick(b, "bm_channelName", "channelName", default=channames.get(str(cid), ""))),
            channel_ref=(str(pick(b, "bm_channelRefId")) if pick(b, "bm_channelRefId") is not None else None),
            total_amount=num(pick(b, "bm_totalAmt", "totalAmt")), currency=str(pick(b, "bm_currencyCode", default="INR"))[:3],
            lines=lines))
    return out


def parse_detail(data: Any) -> BookingDetail | None:
    if not isinstance(data, dict):
        return None
    rows = _lines(pick(data, "roomidandpackageidrows", default=[]))
    lines = []
    for r in rows:
        rates = [num(x) for x in str(pick(r, "baseRate", "base_rate", default="")).split(":") if x.strip()]
        rid, plan = pick(r, "roomId", "room_id"), pick(r, "ratePlanId", "rate_plan_id")
        lines.append(DetailLine(str(rid) if rid is not None else None, str(plan) if plan is not None else None,
                                integer(pick(r, "rooms", "noofrooms")) or 1, [x for x in rates if x is not None], num(pick(r, "amount"))))
    if not lines:
        return None
    return BookingDetail(lines, num(pick(data, "RoomTotal", "roomTotal")), num(pick(data, "TotalTaxes", "totalTaxes")))


def skeleton(v: Any, depth: int = 0, max_items: int = 3) -> Any:
    """Structure of a response with every text value hidden, for fixing parsers without copying guest data."""
    if depth > 6:
        return "…"
    if isinstance(v, dict):
        keys = list(v.keys())
        out = {str(k): skeleton(v[k], depth + 1, max_items) for k in keys[:25]}
        if len(keys) > 25:
            out["…"] = f"{len(keys) - 25} more keys"
        return out
    if isinstance(v, list):
        return [skeleton(x, depth + 1, max_items) for x in v[:max_items]] + ([f"… {len(v) - max_items} more"] if len(v) > max_items else [])
    if isinstance(v, str):
        # dates, status codes and short numbers stay; anything that could be a name, phone or email is hidden
        if _DATE_KEY.match(v) or re.fullmatch(r"[A-Z]{1,3}|[YN]|\d{1,6}(\.\d+)?", v):
            return v
        return f"<text {len(v)}>"
    if isinstance(v, int) and not isinstance(v, bool) and abs(v) >= 10**7:
        return "<number>"
    return v
