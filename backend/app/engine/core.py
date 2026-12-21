"""The revenue model for one property: nightly demand, compset, recommendations, history and leaks.

Ported from createApp() in the MVP. Until the PMS / rate-shop integrations exist the
numbers come from a seeded generator; persisted user actions (applied rates, restrictions,
review replies, group quote) are layered on top through HotelState.
"""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .fmt import MON, clamp, fmt_d, inr, jr, js_dow, x99
from .rng import Rng

CHANNEL_NAMES = ["Direct", "MakeMyTrip", "Goibibo", "Booking.com", "Agoda"]
LEAD_LABELS = ["Same day to 3 days", "4 to 7 days", "8 to 14 days", "15 to 30 days", "31 to 60 days", "60+ days"]


@dataclass
class HotelState:
    overrides: dict[str, int] = field(default_factory=dict)
    restrictions: set[str] = field(default_factory=set)
    log: list[dict] = field(default_factory=list)  # newest first
    group: dict | None = None
    reviews: list[dict] = field(default_factory=list)


def demand_factor(o: float) -> float:
    return 0.88 if o < 0.45 else 0.94 if o < 0.6 else 1 if o < 0.75 else 1.07 if o < 0.88 else 1.15 if o < 0.95 else 1.25


def eff(c: dict) -> float:
    """Effective channel cost: commission plus 18% GST on it when the room is in the no-ITC slab."""
    return c["comm"] * (1.18 if c["adr"] <= 7500 else 1)


def season(rules: dict, d: date) -> float:
    for m, a, b, v in rules["rules"]:
        if d.month == m and a <= d.day <= b:
            return v
    return rules["default"]


def _index_events(rows: list) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for k, name, w in rows:
        out.setdefault(k, []).append({"name": name, "w": w})
    return out


def _add_month(y: int, m: int, n: int) -> tuple[int, int]:
    t = y * 12 + (m - 1) + n
    return t // 12, t % 12 + 1


class HotelModel:
    def __init__(self, cfg: dict, today: date, state: HotelState):
        self.cfg = cfg
        self.today = today
        self.state = state
        self.rt = cfg["roomtypes"]
        self.cap = sum(r["cap"] for r in self.rt)
        self.floor, self.ceil = cfg["floor"], cfg["ceil"]
        self.comp = cfg["comp"]
        self.channels = cfg["channels"]
        self.events = _index_events(cfg["events"])
        scores = sorted([cfg["score"]] + [c["score"] for c in self.comp], reverse=True)
        self.score_rank = scores.index(cfg["score"]) + 1
        self.pos_adj = 1.02 if self.score_rank <= 2 else 0.98 if self.score_rank == 3 else 0.95
        self.months = [_add_month(today.year, today.month, n) for n in range(4)]
        self.days = self._build_days()
        self.fut = [x for x in self.days if x["i"] >= 0]
        self.past = [x for x in self.days if x["i"] < 0]
        self.by_key = {x["k"]: x for x in self.days}
        self.hist = self._build_hist()
        self.pick = self._build_pick()
        self.group = dict(state.group or cfg["group"])
        self.log = state.log + self._seed_log()
        self._mtd()

    # ---------------------------------------------------------------- pricing
    def bar_table(self, d: date) -> int:
        bar = self.cfg["bar"]
        k = d.isoformat()
        if k in bar["peak"]:
            return bar["peak"][k]
        hi = js_dow(d) in self.cfg["hi_days"]
        return x99((bar["hi"] if hi else bar["lo"]) * (bar["month"].get(str(d.month)) or 1))

    def budget(self, m: int) -> dict:
        b = self.cfg["budget"].get(str(m))
        if b:
            return b
        return {"occ": 0.6, "adr": self.cfg["bar"]["lo"]}

    def _build_days(self) -> list[dict]:
        cfg, R, cap = self.cfg, Rng(self.cfg["seed"]), self.cap
        out = []
        for i in range(-(self.today.day - 1), 90):
            d = self.today + timedelta(days=i)
            k, dow = d.isoformat(), js_dow(d)
            hi, lo = dow in cfg["hi_days"], dow in cfg["lo_days"]
            evs = self.events.get(k, [])
            ev_w = sum(e["w"] for e in evs)
            s = season(cfg["season"], d)
            demand = clamp(0.54 + s + (0.16 if hi else 0) - (0.14 if lo else 0) + ev_w + (R() - 0.5) * 0.1, 0.25, 1)
            fc = min(cap, jr(demand * cap))
            frac = 1 if i <= 0 else math.pow(max(0.12, 1 - i / 60), 0.9)
            otb = min(fc, jr(fc * frac * (0.9 + R() * 0.14)))
            stly = max(0, jr(otb * (0.78 + R() * 0.3)))
            sc = cap / 42
            p1 = 0
            if 0 < i < 60 and R() < (0.35 if demand > 0.8 else 0.12) * sc:
                p1 = 1 + (1 if R() < 0.2 else 0)
            p7 = 0
            if 0 < i < 75:
                p7 = p1 + (1 + jr(R() * 1.5) if R() < min(0.9, (0.6 if demand > 0.8 else 0.3) * sc) else 0)
            comp = [jr(c["base"] * (1 + s * 1.1 + (0.12 if hi else 0) - (0.08 if lo else 0) + ev_w * 0.8) * (0.95 + R() * 0.1) / 50) * 50 for c in self.comp]
            srt = sorted(comp)
            median = srt[len(srt) // 2]
            cur = self.bar_table(d)
            pace = otb / stly if stly else 1
            pace_adj = 1.04 if pace > 1.15 else 0.97 if pace < 0.9 else 1
            df = demand_factor(demand)
            rec = clamp(x99(median * self.pos_adj * df * pace_adj), self.floor, self.ceil)
            restr = None
            if d.month == 12 and d.day == 31 and cfg["mlos_dow"] >= 0:
                restr = "Min stay 3 nights"
            elif demand >= 0.92 and dow == cfg["mlos_dow"]:
                restr = "Min stay 2 nights"
            parity = {c: cur for c in CHANNEL_NAMES}
            if 0 <= i < 14:
                if R() < 0.35:
                    parity["Agoda"] = cur - 350
                if R() < 0.2:
                    parity["MakeMyTrip"] = x99(cur * 0.93)
                    parity["Goibibo"] = parity["MakeMyTrip"]
            split = [min(r["cap"], jr(otb * r["cap"] / cap)) for r in self.rt]
            actual_adr = jr(cur * (0.9 + R() * 0.06))
            x = dict(i=i, d=d, k=k, dow=dow, hi=hi, evs=evs, ev_w=ev_w, demand=demand, fc=fc, otb=otb, stly=stly, p1=p1, p7=p7,
                     comp=comp, median=median, min=srt[0], max=srt[-1], cur=cur, rec=rec, df=df, pace_adj=pace_adj, pace=pace,
                     restr=restr, restr_applied=k in self.state.restrictions, parity=parity, split=split, actual_adr=actual_adr, applied=False)
            if i >= 0 and k in self.state.overrides:
                v = self.state.overrides[k]
                x["rec"], x["applied"] = v, True
                for c in parity:
                    parity[c] = v
            out.append(x)
        return out

    def gap(self, x: dict) -> float:
        return (x["rec"] - x["cur"]) / x["cur"]

    def flagged(self, x: dict) -> bool:
        return x["i"] >= 0 and not x["applied"] and abs(self.gap(x)) >= 0.05

    def rate_of(self, x: dict) -> int:
        return x["rec"] if x["applied"] else x["cur"]

    def impact(self, x: dict) -> float:
        rem = max(0, x["fc"] - x["otb"])
        if x["rec"] > x["cur"]:
            return (x["rec"] - x["cur"]) * rem * 0.9
        gained = jr((self.cap - x["fc"]) * 0.3)
        return max(0, gained * x["rec"] - (x["cur"] - x["rec"]) * rem)

    def flagged30(self) -> list[dict]:
        return [x for x in self.fut if x["i"] < 30 and self.flagged(x)]

    def parity_bad(self, x: dict) -> bool:
        return any(c != "Direct" and v < x["parity"]["Direct"] for c, v in x["parity"].items())

    def parity_issues(self) -> int:
        return sum(1 for x in self.fut[:14] if self.parity_bad(x))

    def pending_reviews(self) -> int:
        return sum(1 for r in self.state.reviews if r["status"] == "pending")

    def badges(self) -> dict:
        return {"calendar": len(self.flagged30()), "compset": self.parity_issues(), "reputation": self.pending_reviews()}

    # ------------------------------------------------------------- aggregates
    def month_agg(self, y: int, m: int) -> dict:
        ds = [x for x in self.days if x["d"].year == y and x["d"].month == m]
        n_days = calendar.monthrange(y, m)[1]
        b = self.budget(m)
        past = [x for x in ds if x["i"] < 0]
        fut = [x for x in ds if x["i"] >= 0]
        past_rev = sum(x["otb"] * x["actual_adr"] for x in past)
        fc_rev = past_rev + sum(x["fc"] * self.rate_of(x) * 0.93 for x in fut)
        return {"label": f"{MON[m - 1]} {y}", "y": y, "m": m, "n_days": n_days,
                "otb": sum(x["otb"] for x in ds), "stly": sum(x["stly"] for x in ds), "fc": sum(x["fc"] for x in ds),
                "bud_rn": jr(n_days * self.cap * b["occ"]), "bud_rev": n_days * self.cap * b["occ"] * b["adr"],
                "fc_rev": fc_rev, "shown": len(ds), "last_day": ds[-1]["d"].day if ds else 0}

    def _mtd(self):
        n = len(self.past)
        self.mtd_rn = sum(x["otb"] for x in self.past)
        self.mtd_rev = sum(x["otb"] * x["actual_adr"] for x in self.past)
        self.mtd_occ = self.mtd_rn / (n * self.cap) if n else 0
        self.mtd_adr = self.mtd_rev / self.mtd_rn if self.mtd_rn else 0
        self.mtd_revpar = self.mtd_rev / (n * self.cap) if n else 0
        self.stly_occ = self.mtd_occ - 0.047
        self.stly_adr = self.mtd_adr * 0.958
        b = self.budget(self.today.month)
        self.bud_occ, self.bud_adr = b["occ"], b["adr"]

    # ---------------------------------------------------------------- history
    def _build_hist(self) -> list[dict]:
        cfg, cap = self.cfg, self.cap
        R = Rng(cfg["seed"] + 7)
        avg_base = sum(c["base"] for c in self.comp) / len(self.comp)
        hev = _index_events(cfg["hist_events"])
        pg = cfg["past_group"]
        self.pg_keys = {(date.fromisoformat(pg["arr"]) + timedelta(days=n)).isoformat() for n in range(pg["nights"])}
        out = []
        for i in range(-90, 0):
            d = self.today + timedelta(days=i)
            k, dow = d.isoformat(), js_dow(d)
            hi, lo = dow in cfg["hi_days"], dow in cfg["lo_days"]
            evs = hev.get(k, [])
            ev_w = sum(e["w"] for e in evs)
            s = cfg["hist_season"][d.month - 1]
            demand = clamp(0.54 + s + (0.16 if hi else 0) - (0.14 if lo else 0) + ev_w + (R() - 0.5) * 0.1, 0.2, 1.05)
            median = jr(avg_base * (1 + s * 1.1 + (0.12 if hi else 0) - (0.08 if lo else 0) + ev_w * 0.8) * (0.95 + R() * 0.1) / 50) * 50
            rate = self.bar_table(d)
            opt = clamp(x99(median * self.pos_adj * demand_factor(min(1, demand))), self.floor, self.ceil)
            ratio = rate / opt
            sold = clamp(jr(cap * (demand * (1 - (ratio - 1) * 1.2) if ratio > 1 else demand * (1 + (1 - ratio) * 0.8))), 0, cap)
            typ, loss, story = None, 0.0, ""
            if k not in self.pg_keys:
                if sold >= cap * 0.9 and opt > rate * 1.05:
                    typ, loss = "cheap", (opt - rate) * sold * 0.9
                    story = f"Full {jr(4 + (opt / rate - 1) * 70)} days before arrival at {inr(rate)}. Compset median was {inr(median)}, so about {inr(opt)} was achievable."
                elif rate > opt * 1.08 and sold < cap * 0.85:
                    at_opt = min(cap, jr(cap * demand))
                    lost = at_opt * opt - sold * rate
                    if lost > 0:
                        typ, loss = "high", lost
                        story = f"{cap - sold} rooms empty at {inr(rate)} while the compset median was {inr(median)}. At {inr(opt)} about {at_opt - sold} more would have sold."
            out.append(dict(d=d, k=k, evs=evs, demand=demand, median=median, rate=rate, opt=opt, sold=sold, type=typ, loss=loss, story=story))
        return out

    def _build_pick(self) -> list[dict]:
        R, sc = Rng(self.cfg["seed"] + 1), self.cap / 42
        out = []
        for i in range(13, -1, -1):
            d = self.today - timedelta(days=i)
            b = jr((6 + R() * 10) * sc)
            c = -jr(R() * 3 * sc)
            out.append({"l": f"{d.day} {MON[d.month - 1]}", "b": b, "c": c})
        return out

    def channel(self, name: str) -> dict | None:
        return next((c for c in self.channels if c["n"] == name), None)

    def leaks(self) -> dict:
        cheap = [x for x in self.hist if x["type"] == "cheap"]
        high = [x for x in self.hist if x["type"] == "high"]
        ag, dr = self.channel("Agoda"), self.channel("Direct website")
        parity = self.cfg["parity_bookings"] * ag["adr"] * (eff(ag) - eff(dr)) if ag and dr else 0
        pg = self.cfg["past_group"]
        gl, gd = 0.0, 0
        g_n = [x for x in self.hist if x["k"] in self.pg_keys]
        for x in g_n:
            reg = min(self.cap, jr(self.cap * min(1, x["demand"])))
            disp = max(0, reg - (self.cap - pg["rooms"]))
            gd += disp
            gl += max(0, disp * (x["opt"] - pg["rate"]))
        cheap_l, high_l = sum(x["loss"] for x in cheap), sum(x["loss"] for x in high)
        revenue = sum(x["sold"] * x["rate"] for x in self.hist)
        return {"cheap": cheap, "high": high, "cheap_l": cheap_l, "high_l": high_l, "parity": parity, "ag": ag, "dir": dr,
                "gl": gl, "gd": gd, "g_n": g_n, "revenue": revenue, "total": cheap_l + high_l + parity + gl}

    # ------------------------------------------------------------------ misc
    def _seed_log(self) -> list[dict]:
        who = ["Revenue manager", "System, accepted by RM", "Revenue manager", "Front office manager", "System, accepted by RM", "Revenue manager"]
        whys = ["Compset moved up", "Pickup ahead of last year", "Event added to calendar", "Pickup stalled", "Matched compset median", "Group block released"]
        when = [(1, 18, 42), (1, 11, 5), (2, 17, 30), (3, 10, 12), (4, 16, 48), (5, 9, 20)]
        out = []
        for j, i in enumerate([3, 8, 12, 19, 26, 33]):
            if i >= len(self.fut):
                continue
            x = self.fut[i]
            up = whys[j] != "Pickup stalled"
            dd, hh, mm = when[j]
            out.append({"when": datetime.combine(self.today - timedelta(days=dd), time(hh, mm)), "k": x["k"],
                        "from": x["cur"] + (-500 if up else 500), "to": x["cur"], "by": who[j], "why": whys[j]})
        return out

    def group_dates(self) -> str:
        a = date.fromisoformat(self.group["arr"])
        b = a + timedelta(days=self.group["nights"] - 1)
        return f"{a.day} to {b.day} {MON[b.month - 1]}" if self.group["nights"] > 1 else f"{a.day} {MON[a.month - 1]}"

    def day_out(self, x: dict) -> dict:
        return {"k": x["k"], "i": x["i"], "label": fmt_d(x["d"]), "events": [e["name"] for e in x["evs"]], "hi": x["hi"],
                "demand": x["demand"], "fc": x["fc"], "otb": x["otb"], "stly": x["stly"], "p1": x["p1"], "p7": x["p7"],
                "cur": x["cur"], "rec": x["rec"], "rate": self.rate_of(x), "applied": x["applied"],
                "flagged": self.flagged(x), "gap": self.gap(x), "restr": x["restr"], "restr_applied": x["restr_applied"],
                "median": x["median"], "min": x["min"], "max": x["max"], "actual_adr": x["actual_adr"],
                "parity_issue": 0 <= x["i"] < 14 and self.parity_bad(x), "impact": self.impact(x) if self.flagged(x) else 0}
