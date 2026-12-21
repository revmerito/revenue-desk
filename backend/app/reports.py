"""Reports as structured documents (sections of blocks with typed cells), from real data.

Cell shapes the frontend renders (and CSV export flattens):
  plain str / number · {"inr": n} · {"lakh": n} · {"pct": f} · {"vp": [a, b]} · {"vpt": [a, b]}
  {"delta": n, "fmt": "int"|"inr"} · {"pill": text, "tone": good|warn|bad|n} · {"text": s, "note": s2}
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select

from .analytics import LY, HotelData, div
from .engine.fmt import MONTH_FULL, fmt_d
from .models import Reservation

REPORTS = [
    ["flash", "Daily flash", "Yesterday, month to date, next 7 nights"],
    ["pickup", "Pickup report", "Next 30 nights, 1 and 7 day pickup"],
    ["cancel", "Cancellations & no-shows", "Bookings made in the last 30 days, by channel"],
]


def INR(n): return {"inr": n} if n is not None else "—"
def PCT(n): return {"pct": n} if n is not None else "—"
def VP(a, b): return {"vp": [a, b]} if a is not None and b else "—"
def VPT(a, b): return {"vpt": [a, b]} if a is not None and b is not None else "—"
def PILL(t, tone="n"): return {"pill": t, "tone": tone}
def DELTA(n, f="int"): return {"delta": n, "fmt": f}
def NOTE(t, n): return {"text": t, "note": n} if n else t


def row(*cells, total=False): return {"cells": list(cells), "total": total}
def table(head, rows): return {"kind": "table", "head": head, "rows": rows}
def note(text): return {"kind": "note", "text": text}
def bullets(items): return {"kind": "bullets", "items": [i for i in items if i]}
def kv(items): return {"kind": "kv", "items": [{"value": v, "label": l} for v, l in items]}
def sec(title, *blocks, sub=None): return {"title": title, "sub": sub, "blocks": list(blocks)}


def _no_data(hd: HotelData) -> list | None:
    if not hd.has_bookings():
        return [sec("No bookings yet", note("Sign in once on Connect STAAH, link this hotel, and run a bookings sync. This report fills from real bookings only."))]
    return None


def r_flash(hd: HotelData) -> list:
    t = hd.today
    y = t - timedelta(days=1)
    yd = hd.period(y, t)
    ly = hd.period(y - LY, t - LY) if hd.stly_ok(y) else None
    mstart = date(t.year, t.month, 1)
    mtd = hd.period(mstart, t) if t > mstart else None
    mly = hd.period(mstart - LY, t - LY) if mtd and hd.stly_ok(mstart) else None
    b = hd.budget(t.year, t.month)
    head = ["", "Rooms sold", "Occupancy", "ADR", "RevPAR", "Room revenue"]
    rows = [row("Yesterday", yd["rooms"], PCT(yd["occ"]), INR(yd["adr"]), INR(yd["revpar"]), INR(yd["revenue"]))]
    if ly:
        rows.append(row("Same day last year", ly["rooms"], PCT(ly["occ"]), INR(ly["adr"]), INR(ly["revpar"]), INR(ly["revenue"])))
    secs = [sec(f"Yesterday · {fmt_d(y)}", table(head, rows))]
    if mtd:
        mrows = [row(f"{MONTH_FULL[t.month - 1]} to date", mtd["rooms"], PCT(mtd["occ"]), INR(mtd["adr"]), INR(mtd["revpar"]), INR(mtd["revenue"]))]
        if mly:
            mrows.append(row("Same time last year", mly["rooms"], PCT(mly["occ"]), INR(mly["adr"]), INR(mly["revpar"]), INR(mly["revenue"])))
            mrows.append(row("Change", DELTA(mtd["rooms"] - mly["rooms"]), VPT(mtd["occ"], mly["occ"]), VP(mtd["adr"], mly["adr"]),
                             VP(mtd["revpar"], mly["revpar"]), VP(mtd["revenue"], mly["revenue"]), total=True))
        if b:
            mrows.append(row("Budget", "—", PCT(b.occ), INR(b.adr), INR(b.occ * b.adr if b.occ is not None and b.adr else None), "—"))
        secs.append(sec("Month to date", table(head, mrows)))
    nxt = hd.days(t, t + timedelta(days=7))
    secs.append(sec("Next 7 nights", table(["Night", "On books", "Occupancy", "Rate loaded", "Picked up 24h", "Picked up 7d"],
                                           [row(x["label"], x["otb"], PCT(x["occ"]), INR(x["bar"]), DELTA(x["p1"]), DELTA(x["p7"])) for x in nxt])))
    if not hd.cap:
        secs.append(sec("Note", note("Occupancy and RevPAR need room counts (Hotel settings → Room types).")))
    return secs


def r_pickup(hd: HotelData) -> list:
    t = hd.today
    nxt = hd.days(t, t + timedelta(days=30))
    rows = [row(NOTE(x["label"], ", ".join(x["events"])), x["otb"], PCT(x["occ"]), DELTA(x["p1"]), DELTA(x["p7"]),
                x["stly"] if x["stly"] is not None else "—", INR(x["bar"])) for x in nxt]
    rows.append(row("Total", sum(x["otb"] for x in nxt), "", DELTA(sum(x["p1"] for x in nxt)), DELTA(sum(x["p7"] for x in nxt)), "", "", total=True))
    hot = sorted(nxt, key=lambda x: -x["p7"])[:3]
    return [sec("Next 30 nights", table(["Night", "On books", "Occupancy", "Pickup 24h", "Pickup 7d", "STLY", "Rate loaded"], rows),
                bullets([f"Fastest pickup: {x['label']} (+{x['p7']} rooms in 7 days)" for x in hot if x["p7"] > 0]))]


def r_cancel(hd: HotelData) -> list:
    since = hd.now - timedelta(days=30)
    res = list(hd.db.scalars(select(Reservation).where(Reservation.hotel_id == hd.h.id, Reservation.booked_at > since)))
    by = defaultdict(lambda: {"made": 0, "canc": 0, "ns": 0, "lost": 0.0})
    for r in res:
        x = by[r.channel_name or "Unknown"]
        x["made"] += 1
        if r.status == "cancelled":
            x["canc"] += 1
            x["lost"] += r.total_amount or 0
        if r.status == "no_show":
            x["ns"] += 1
    rows = [row(k, v["made"], v["canc"], PCT(div(v["canc"], v["made"])), v["ns"], INR(round(v["lost"])))
            for k, v in sorted(by.items(), key=lambda kv_: -kv_[1]["made"])]
    tot = {k: sum(v[k] for v in by.values()) for k in ("made", "canc", "ns", "lost")}
    rows.append(row("Total", tot["made"], tot["canc"], PCT(div(tot["canc"], tot["made"])), tot["ns"], INR(round(tot["lost"])), total=True))
    return [sec("By channel", table(["Channel", "Bookings made", "Cancelled", "Cancel rate", "No-shows", "Value cancelled"], rows),
                note("Value cancelled is the booking total as STAAH reports it (may include taxes)."))]


BUILDERS = {"flash": r_flash, "pickup": r_pickup, "cancel": r_cancel}


def build_report(hd: HotelData, rep: str) -> dict | None:
    meta = next((r for r in REPORTS if r[0] == rep), None)
    if not meta:
        return None
    secs = _no_data(hd) or BUILDERS[rep](hd)
    return {"id": rep, "title": meta[1], "period": meta[2], "generated": datetime.now().strftime("%d %b %Y, %H:%M"), "sections": secs}

