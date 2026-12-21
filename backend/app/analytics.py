"""Every number on the screens, computed from synced reservations and rates.

Nothing here invents data: when an input is missing (no capacity, no budget, no
commission, no history yet) the value is None and the page says what is needed.
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .engine.fmt import MON, fmt_d, short_d
from .models import AriDay, Budget, Channel, Event, Hotel, Reservation, ReservationNight, RoomType, StaahConnection
from .staah.base import ON_BOOKS
from .staah.sync import local_today

LEAD_LABELS = ["Same day to 3 days", "4 to 7 days", "8 to 14 days", "15 to 30 days", "31 to 60 days", "60+ days"]
LEAD_EDGES = [3, 7, 14, 30, 60]
LY = timedelta(days=364)  # same weekday last year
GST = 0.18


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def div(a, b):
    return a / b if b else None


@dataclass
class Night:
    stay: date
    rooms: int
    revenue: float
    room_id: str | None
    status: str
    booked_at: datetime
    cancelled_at: datetime | None
    channel: str
    res_id: int
    arrival: date
    departure: date


def load_nights(db: Session, hid: int, start: date, end: date) -> list[Night]:
    q = (select(ReservationNight.stay_date, ReservationNight.rooms, ReservationNight.revenue, ReservationNight.staah_room_id,
                Reservation.status, Reservation.booked_at, Reservation.cancelled_at, Reservation.channel_name, Reservation.id,
                Reservation.arrival, Reservation.departure)
         .join(Reservation, Reservation.id == ReservationNight.reservation_id)
         .where(ReservationNight.hotel_id == hid, ReservationNight.stay_date >= start, ReservationNight.stay_date < end))
    return [Night(*r) for r in db.execute(q)]


def on_books(n: Night, asof: datetime | None) -> bool:
    """On the books now (asof None), or as it stood at `asof` (for same-time-last-year and pickup)."""
    if asof is None:
        return n.status in ON_BOOKS
    if n.booked_at > asof:
        return False
    if n.status in ON_BOOKS:
        return True
    return n.status == "cancelled" and n.cancelled_at is not None and n.cancelled_at > asof


def otb_by_night(db: Session, hid: int, start: date, end: date, asof: datetime | None = None) -> dict[date, tuple[int, float]]:
    out: dict[date, list] = {}
    for n in load_nights(db, hid, start, end):
        if on_books(n, asof):
            v = out.setdefault(n.stay, [0, 0.0])
            v[0] += n.rooms
            v[1] += n.revenue
    return {k: (v[0], v[1]) for k, v in out.items()}


class HotelData:
    """Everything one hotel's pages need, loaded once per request."""

    def __init__(self, db: Session, hotel: Hotel):
        self.db, self.h = db, hotel
        self.now = utcnow()
        self.today = local_today(hotel)
        self.rooms = list(db.scalars(select(RoomType).where(RoomType.hotel_id == hotel.id).order_by(RoomType.priority, RoomType.id)))
        self.base_rooms = [r for r in self.rooms if r.active and not r.parent_staah_room_id]
        counts = [r.count for r in self.base_rooms if r.count]
        self.cap: int | None = sum(counts) if counts else None
        self.conn = db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == hotel.id))
        self.channels = {c.staah_channel_id: c for c in db.scalars(select(Channel).where(Channel.hotel_id == hotel.id))}
        self.channels_by_name = {c.name: c for c in self.channels.values()}
        self.budgets = {b.month: b for b in db.scalars(select(Budget).where(Budget.hotel_id == hotel.id))}
        self.events = list(db.scalars(select(Event).where(Event.hotel_id == hotel.id)))
        self._nights: dict[tuple, list[Night]] = {}

    # ---------------------------------------------------------------- loaders
    def nights(self, start: date, end: date) -> list[Night]:
        k = (start, end)
        if k not in self._nights:
            self._nights[k] = load_nights(self.db, self.h.id, start, end)
        return self._nights[k]

    def otb(self, start: date, end: date, asof: datetime | None = None) -> dict[date, list]:
        out: dict[date, list] = defaultdict(lambda: [0, 0.0])
        for n in self.nights(start, end):
            if on_books(n, asof):
                out[n.stay][0] += n.rooms
                out[n.stay][1] += n.revenue
        return out

    def ari(self, start: date, end: date) -> dict[date, list[AriDay]]:
        out: dict[date, list[AriDay]] = defaultdict(list)
        for a in self.db.scalars(select(AriDay).where(AriDay.hotel_id == self.h.id, AriDay.stay_date >= start, AriDay.stay_date < end)):
            out[a.stay_date].append(a)
        return out

    def events_on(self, d: date) -> list[str]:
        return [e.name for e in self.events if e.date_from <= d <= e.date_to]

    def has_bookings(self) -> bool:
        return self.db.scalar(select(Reservation.id).where(Reservation.hotel_id == self.h.id).limit(1)) is not None

    def history_from(self) -> date | None:
        return self.conn.history_from if self.conn else None

    def stly_ok(self, d: date) -> bool:
        """We can only compare with last year if bookings for last year's night were pulled."""
        hf = self.history_from()
        return bool(hf) and hf <= d - LY - timedelta(days=120)

    def budget(self, y: int, m: int):
        return self.budgets.get(f"{y}-{m:02d}")

    # ---------------------------------------------------------------- per night
    def base_ids(self) -> set[str]:
        return {r.staah_room_id for r in self.base_rooms}

    def night_ari(self, rows: list[AriDay]) -> dict:
        base = [a for a in rows if not a.rate_plan_id and a.staah_room_id in self.base_ids()] or [a for a in rows if not a.rate_plan_id]
        rates = [a.rate for a in base if a.rate]
        avail = [a.avail for a in base if a.avail is not None]
        tags = []
        if any(a.stop_sell for a in base):
            tags.append("Stop sell")
        if any(a.cta for a in base):
            tags.append("CTA")
        if any(a.ctd for a in base):
            tags.append("CTD")
        mls = max([a.min_stay or 0 for a in base] or [0])
        if mls > 1:
            tags.append(f"Min {mls} nights")
        synced = max([a.synced_at for a in rows], default=None)
        return {"bar": min(rates) if rates else None, "avail": sum(avail) if avail else None, "tags": tags,
                "ari_synced_at": synced.isoformat() + "Z" if synced else None}

    def pickup(self, start: date, end: date, hours: int) -> dict[date, int]:
        """Net rooms added per night in the last `hours`: new bookings minus cancellations."""
        since = self.now - timedelta(hours=hours)
        out: dict[date, int] = defaultdict(int)
        for n in self.nights(start, end):
            if n.status in ON_BOOKS and n.booked_at > since:
                out[n.stay] += n.rooms
            if n.status == "cancelled" and n.cancelled_at and n.cancelled_at > since and n.booked_at <= since:
                out[n.stay] -= n.rooms
        return out

    def pickup_total(self, hours: int) -> int:
        return sum(self.pickup(self.today, self.today + timedelta(days=400), hours).values())

    def days(self, start: date, end: date) -> list[dict]:
        otb = self.otb(start, end)
        ly = self.otb(start - LY, end - LY, self.now - LY)
        ari = self.ari(start, end)
        p1, p7 = self.pickup(start, end, 24), self.pickup(start, end, 24 * 7)
        out = []
        d = start
        while d < end:
            rooms, rev = otb.get(d, [0, 0.0])
            a = self.night_ari(ari.get(d, []))
            ly_rooms = ly.get(d - LY, [0, 0.0])[0] if self.stly_ok(d) else None
            out.append({"k": d.isoformat(), "label": fmt_d(d), "past": d < self.today, "events": self.events_on(d),
                        "otb": rooms, "revenue": round(rev), "adr": round(rev / rooms) if rooms else None,
                        "occ": div(rooms, self.cap), "stly": ly_rooms, "p1": p1.get(d, 0), "p7": p7.get(d, 0), **a})
            d += timedelta(days=1)
        return out

    # ---------------------------------------------------------------- periods
    def period(self, start: date, end: date, asof: datetime | None = None) -> dict:
        n_days = (end - start).days
        rooms = rev = 0
        for v in self.otb(start, end, asof).values():
            rooms += v[0]
            rev += v[1]
        occ = div(rooms, (self.cap or 0) * n_days)
        return {"rooms": rooms, "revenue": round(rev), "occ": occ, "adr": div(rev, rooms), "revpar": div(rev, (self.cap or 0) * n_days), "days": n_days}

    def month_range(self, y: int, m: int) -> tuple[date, date]:
        last = calendar.monthrange(y, m)[1]
        return date(y, m, 1), date(y, m, last) + timedelta(days=1)


def add_month(y: int, m: int, n: int) -> tuple[int, int]:
    t = y * 12 + (m - 1) + n
    return t // 12, t % 12 + 1


# ==================================================================== pages
def freshness(hd: HotelData) -> dict:
    c = hd.conn
    iso = lambda x: x.isoformat() + "Z" if x else None  # noqa: E731
    return {"connected": bool(c), "mode": c.mode if c else None, "status": c.status if c else "not_connected",
            "error": c.last_error if c else None, "ari_at": iso(c.last_ari_at) if c else None,
            "bookings_at": iso(c.last_bookings_at) if c else None, "history_from": c.history_from.isoformat() if c and c.history_from else None}


def setup_gaps(hd: HotelData) -> list[dict]:
    gaps = []
    if not hd.conn:
        gaps.append({"key": "staah", "text": "Connect STAAH so bookings and rates flow in", "to": "settings?tab=sources"})
    if hd.conn and not hd.cap:
        gaps.append({"key": "rooms", "text": "Room counts are missing: run a rates sync or enter them in Room types", "to": "settings?tab=rooms"})
    if hd.channels and not any(c.commission_pct is not None for c in hd.channels.values()):
        gaps.append({"key": "commission", "text": "Enter channel commissions to see the real cost of each booking", "to": "settings?tab=channels"})
    if not hd.budget(hd.today.year, hd.today.month):
        gaps.append({"key": "budget", "text": f"Add the {MON[hd.today.month - 1]} budget to compare against it", "to": "settings?tab=budget"})
    if hd.h.floor is None or hd.h.ceiling is None:
        gaps.append({"key": "limits", "text": "Set a price floor and ceiling", "to": "settings?tab=property"})
    return gaps


def today_view(hd: HotelData) -> dict:
    t = hd.today
    mstart = date(t.year, t.month, 1)
    mtd = hd.period(mstart, t) if t > mstart else None
    stly = hd.period(mstart - LY, t - LY) if mtd and hd.stly_ok(mstart) else None
    b = hd.budget(t.year, t.month)
    nxt = hd.days(t, t + timedelta(days=30))
    p1, p7 = hd.pickup_total(24), hd.pickup_total(24 * 7)
    ny, nm = add_month(t.year, t.month, 1)
    ns, ne = hd.month_range(ny, nm)
    n_otb = hd.period(ns, ne)
    n_ly = hd.period(ns - LY, ne - LY, hd.now - LY) if hd.stly_ok(ns) else None

    acts = []
    f = freshness(hd)
    if f["status"] in ("expired", "error"):
        acts.append({"sev": "bad", "title": "STAAH sync stopped", "sub": f["error"] or "Reconnect STAAH on the Data sources tab.", "cta": ["Data sources", "settings?tab=sources"]})
    hot = [x for x in nxt if x["occ"] is not None and x["occ"] >= 0.85 and "Stop sell" not in x["tags"]]
    if hot:
        acts.append({"sev": "warn", "title": f"{len(hot)} {'night is' if len(hot) == 1 else 'nights are'} 85%+ booked in the next 30 days",
                     "sub": "Check the rate is high enough before the last rooms go: " + ", ".join(x["label"] for x in hot[:4]) + (" and more" if len(hot) > 4 else ""),
                     "cta": ["Open calendar", "calendar"]})
    build = [x for x in nxt if x["p7"] >= max(3, round((hd.cap or 30) * 0.1))]
    if build:
        acts.append({"sev": "warn", "title": f"Demand building on {len(build)} {'night' if len(build) == 1 else 'nights'}",
                     "sub": "Picked up fast in the last 7 days: " + ", ".join(f"{x['label']} (+{x['p7']})" for x in build[:4]), "cta": ["Pace & pickup", "pace"]})
    soft = [x for x in nxt[:14] if x["occ"] is not None and x["occ"] < 0.4]
    if soft:
        acts.append({"sev": "info", "title": f"{len(soft)} soft {'night' if len(soft) == 1 else 'nights'} in the next 14 days",
                     "sub": "Under 40% on the books: " + ", ".join(x["label"] for x in soft[:4]) + ". Consider a package, a mobile deal or a lower rate.",
                     "cta": ["Open calendar", "calendar"]})
    for g in setup_gaps(hd):
        acts.append({"sev": "info", "title": g["text"], "sub": "Setup", "cta": ["Fix", g["to"]]})

    return {
        "month": MON[t.month - 1], "cap": hd.cap, "freshness": f,
        "mtd": mtd, "stly": stly,
        "budget": {"occ": b.occ, "adr": b.adr} if b else None,
        "pickup1": p1, "pickup7": p7,
        "actions": acts, "next14": nxt[:14],
        "next_month": {"label": MON[nm - 1], "otb": n_otb["rooms"], "revenue": n_otb["revenue"], "stly": n_ly["rooms"] if n_ly else None},
        "has_bookings": hd.has_bookings(),
    }


def calendar_view(hd: HotelData) -> dict:
    t = hd.today
    months = [add_month(t.year, t.month, i) for i in range(4)]
    start = date(t.year, t.month, 1)
    end = hd.month_range(*months[-1])[1]
    days = hd.days(start, end)
    agg = defaultdict(int)
    for x in days:
        agg[x["k"][:7]] += x["otb"]
    return {"months": [{"y": y, "m": m, "label": f"{MON[m - 1]} {y}", "otb": agg[f"{y}-{m:02d}"]} for y, m in months],
            "days": days, "cap": hd.cap, "freshness": freshness(hd)}


def day_detail(hd: HotelData, d: date) -> dict:
    day = hd.days(d, d + timedelta(days=1))[0]
    rows = hd.ari(d, d + timedelta(days=1)).get(d, [])
    names = {r.staah_room_id: r for r in hd.rooms}
    nights = [n for n in hd.nights(d, d + timedelta(days=1))]
    sold = defaultdict(int)
    for n in nights:
        if n.status in ON_BOOKS:
            sold[n.room_id] += n.rooms
    rts = []
    for a in sorted(rows, key=lambda a: (names.get(a.staah_room_id).priority if names.get(a.staah_room_id) else 99, a.staah_room_id, a.rate_plan_id)):
        rt = names.get(a.staah_room_id)
        rts.append({"room": rt.name if rt else f"Room {a.staah_room_id}", "plan": a.rate_plan_id or None,
                    "package": bool(rt and rt.parent_staah_room_id), "rate": a.rate, "avail": a.avail, "total": a.total_rooms,
                    "sold": sold.get(a.staah_room_id) if not a.rate_plan_id else None, "min_stay": a.min_stay,
                    "cta": a.cta, "ctd": a.ctd, "stop_sell": a.stop_sell})
    bookings = []
    for n in sorted(nights, key=lambda n: n.booked_at, reverse=True):
        lead = (n.arrival - n.booked_at.date()).days
        bookings.append({"channel": n.channel or "Unknown", "booked": n.booked_at.isoformat() + "Z", "lead": max(0, lead),
                         "nights": (n.departure - n.arrival).days, "rooms": n.rooms, "rate": round(n.revenue / n.rooms) if n.rooms else None,
                         "room": names[n.room_id].name if n.room_id in names else None, "status": n.status})
    return {"day": day, "year": d.year, "cap": hd.cap, "roomtypes": rts, "bookings": bookings[:60],
            "floor": hd.h.floor, "ceiling": hd.h.ceiling}


def pace_view(hd: HotelData) -> dict:
    t = hd.today
    months = []
    for i in range(4):
        y, m = add_month(t.year, t.month, i)
        s, e = hd.month_range(y, m)
        if i == 0:
            s = t
        cur = hd.period(s, e)
        ly = hd.period(s - LY, e - LY, hd.now - LY) if hd.stly_ok(s) else None
        b = hd.budget(y, m)
        bud_rn = round(b.occ * hd.cap * (e - s).days) if b and b.occ is not None and hd.cap else None
        months.append({"label": f"{MON[m - 1]} {y}" + (" (rest)" if i == 0 else ""), "otb": cur["rooms"], "revenue": cur["revenue"], "adr": cur["adr"],
                       "occ": cur["occ"], "stly": ly["rooms"] if ly else None, "stly_revenue": ly["revenue"] if ly else None,
                       "pace": div(cur["rooms"], ly["rooms"]) - 1 if ly and ly["rooms"] else None, "budget_rn": bud_rn})
    nxt = hd.days(t, t + timedelta(days=60))
    stly_known = any(x["stly"] is not None for x in nxt)
    # pickup by booking day, last 14 days (future stays only)
    since = hd.now - timedelta(days=14)
    by_day = defaultdict(lambda: [0, 0])
    lead = [0] * 6
    los = defaultdict(int)
    seen = set()
    for n in hd.nights(t - timedelta(days=200), t + timedelta(days=400)):
        if n.status in ON_BOOKS and n.booked_at > since:
            by_day[n.booked_at.date()][0] += n.rooms
        if n.status == "cancelled" and n.cancelled_at and n.cancelled_at > since:
            by_day[n.cancelled_at.date()][1] += n.rooms
        if n.res_id not in seen and n.status in ON_BOOKS and n.booked_at > hd.now - timedelta(days=180):
            seen.add(n.res_id)
            ld = max(0, (n.arrival - n.booked_at.date()).days)
            lead[next((i for i, e in enumerate(LEAD_EDGES) if ld <= e), 5)] += 1
            los[min(7, max(1, (n.departure - n.arrival).days))] += 1
    days14 = [t - timedelta(days=13 - i) for i in range(14)]
    nb = sum(lead) or None
    return {
        "months": months, "cap": hd.cap,
        "chart": {"labels": [short_d(date.fromisoformat(x["k"])) for x in nxt], "otb": [x["otb"] for x in nxt],
                  "stly": [x["stly"] or 0 for x in nxt] if stly_known else None,
                  "markers": [i for i, x in enumerate(nxt) if x["events"]]},
        "pickup": [{"l": short_d(d), "b": by_day[d][0], "c": by_day[d][1]} for d in days14],
        "lead": [{"label": LEAD_LABELS[i], "v": div(v, nb) or 0} for i, v in enumerate(lead)], "lead_n": sum(lead),
        "los": [{"label": f"{k}{'+' if k == 7 else ''} night{'s' if k > 1 else ''}", "v": div(los[k], nb) or 0} for k in range(1, 8)],
        "stly_note": None if stly_known else "Same time last year appears once booking history for last year is pulled (Data sources → history).",
    }


def channels_view(hd: HotelData, days: int = 90) -> dict:
    """Bookings made in the last `days` days, by channel."""
    since = hd.now - timedelta(days=days)
    res = list(hd.db.scalars(select(Reservation).where(Reservation.hotel_id == hd.h.id, Reservation.booked_at > since)))
    rows: dict[str, dict] = {}
    for r in res:
        k = r.channel_name or "Unknown"
        x = rows.setdefault(k, {"n": k, "channel_id": r.channel_id, "bookings": 0, "cancelled": 0, "rn": 0, "revenue": 0.0})
        if r.status == "cancelled":
            x["cancelled"] += 1
            x["bookings"] += 1
            continue
        if r.status not in ON_BOOKS:
            continue
        x["bookings"] += 1
        for n in r.nights:
            x["rn"] += n.rooms
            x["revenue"] += n.revenue
    total_rn = sum(x["rn"] for x in rows.values())
    gross = sum(x["revenue"] for x in rows.values())
    out, cost_total, gst_total, cost_known = [], 0.0, 0.0, True
    for x in sorted(rows.values(), key=lambda x: -x["revenue"]):
        ch = hd.channels.get(x["channel_id"] or "") or hd.channels_by_name.get(x["n"])
        comm = ch.commission_pct if ch else None
        adr = div(x["revenue"], x["rn"])
        gst = (comm or 0) * GST if ch and ch.gst_on_commission and comm else 0
        cost = (comm + gst) if comm is not None else None
        if cost is None and x["revenue"]:
            cost_known = False
        else:
            cost_total += x["revenue"] * (cost or 0)
            gst_total += x["revenue"] * gst
        out.append({"n": x["n"], "channel_db_id": ch.id if ch else None, "bookings": x["bookings"], "cancel_rate": div(x["cancelled"], x["bookings"]),
                    "rn": x["rn"], "share": div(x["rn"], total_rn) or 0, "revenue": round(x["revenue"]), "adr": round(adr) if adr else None,
                    "comm": comm, "gst": gst if comm is not None else None, "cost": cost, "net": round(adr * (1 - cost)) if adr and cost is not None else None})
    return {"days": days, "rows": out, "gross": round(gross), "rn": total_rn, "cost_total": round(cost_total) if cost_known else None,
            "cost_share": div(cost_total, gross) if cost_known else None, "gst_total": round(gst_total) if cost_known else None,
            "missing_commission": [r["n"] for r in out if r["comm"] is None and r["revenue"]]}


def summary(hd: HotelData) -> dict:
    t = hd.today
    nxt = hd.days(t, t + timedelta(days=7))
    rooms7 = sum(x["otb"] for x in nxt)
    f = freshness(hd)
    mstart = date(t.year, t.month, 1)
    mtd = hd.period(mstart, t) if t > mstart else None
    return {"cap": hd.cap, "occ7": div(rooms7, (hd.cap or 0) * 7), "pickup1": hd.pickup_total(24),
            "mtd_revenue": mtd["revenue"] if mtd else 0, "mtd_occ": mtd["occ"] if mtd else None, "freshness": f, "gaps": len(setup_gaps(hd))}
