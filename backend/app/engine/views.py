"""Screen payloads. Each function turns a HotelModel into the JSON one page needs."""

from __future__ import annotations

import math
from datetime import date, timedelta

from .core import CHANNEL_NAMES, LEAD_LABELS, HotelModel, eff
from .fmt import MON, fmt_d, inr, jr, lakh, ordn, pct, plural, short_d


def today(m: HotelModel) -> dict:
    cur = m.month_agg(*m.months[0])
    nxt = m.month_agg(*m.months[1])
    fl = m.flagged30()
    up = [x for x in fl if x["rec"] > x["cur"]]
    up_imp = sum(m.impact(x) for x in up)
    restr = [x for x in m.fut if x["restr"] and not x["restr_applied"] and x["i"] < 60]
    soft = [x for x in m.fut if x["i"] < 14 and x["demand"] < 0.5]
    dn_imp = sum(m.impact(x) for x in soft if m.flagged(x))
    par, pr = m.parity_issues(), m.pending_reviews()
    acts = []
    if up:
        biggest = max(up, key=m.gap)
        acts.append({"sev": "bad", "title": f"{len(up)} {plural(len(up), 'date', 'dates')} underpriced in the next 30 days",
                     "sub": f"Compset and your pace are ahead of your rate. Biggest gap: {fmt_d(biggest['d'])}.",
                     "impact": up_imp, "cta": ["Open calendar", "calendar"]})
    if par:
        gst = any(c["comm"] > 0 and c["adr"] <= 7500 for c in m.channels)
        acts.append({"sev": "bad", "title": f"OTAs are cheaper than your website on {par} {plural(par, 'date', 'dates')}",
                     "sub": "An Agoda member discount and an MMT promotion are undercutting direct. Guests book where it's cheapest, and an OTA booking "
                            f"costs you up to {pct(max(eff(c) for c in m.channels))} of the room rate{' in commission plus GST' if gst else ' in commission'}.",
                     "impact": None, "cta": ["See parity", "compset"]})
    g = m.group
    acts.append({"sev": "warn", "title": f"Group enquiry: {g['name']}, {g['rooms']} rooms, {m.group_dates()}",
                 "sub": f"Asked rate {inr(g['rate'])}. Check how many regular guests this block pushes out before you reply.",
                 "impact": None, "cta": ["Evaluate quote", "group"]})
    if restr:
        acts.append({"sev": "warn", "title": f"Set length-of-stay restrictions on {len(restr)} peak {plural(len(restr), 'date', 'dates')}",
                     "sub": " · ".join(f"{fmt_d(x['d'])}: {x['restr']}" for x in restr[:3]), "impact": None, "cta": ["Open calendar", "calendar"]})
    if soft:
        names = ", ".join(fmt_d(x["d"]) for x in soft[:4]) + (" and more" if len(soft) > 4 else "")
        acts.append({"sev": "info", "title": f"{len(soft)} soft {plural(len(soft), 'date', 'dates')} in the next 14 days",
                     "sub": f"{names}. Forecast under 50%. Consider a lower rate, a package or a mobile-only deal.",
                     "impact": dn_imp if dn_imp >= 10000 else None, "cta": ["Open calendar", "calendar"]})
    if pr:
        acts.append({"sev": "warn", "title": f"{pr} guest {'review needs' if pr == 1 else 'reviews need'} your approval",
                     "sub": "Positive reviews were already answered. These are complaints.", "impact": None, "cta": ["Open reviews", "reputation"]})
    mon = MON[m.today.month - 1]
    return {
        "kpis": {"month": mon, "mtd_occ": m.mtd_occ, "stly_occ": m.stly_occ, "bud_occ": m.bud_occ,
                 "mtd_adr": m.mtd_adr, "stly_adr": m.stly_adr, "bud_adr": m.bud_adr,
                 "mtd_revpar": m.mtd_revpar, "stly_revpar": m.stly_occ * m.stly_adr,
                 "fc_rev": cur["fc_rev"], "bud_rev": cur["bud_rev"],
                 "pickup1": sum(x["p1"] for x in m.fut), "pickup7": sum(x["p7"] for x in m.fut)},
        "actions": acts,
        "next14": [m.day_out(x) for x in m.fut[:14]],
        "next_month": {"label": MON[nxt["m"] - 1], "otb": nxt["otb"], "stly": nxt["stly"]},
    }


def calendar_view(m: HotelModel) -> dict:
    return {"months": [{"y": y, "m": mm, "label": f"{MON[mm - 1]} {y}", "otb": m.month_agg(y, mm)["otb"]} for y, mm in m.months],
            "days": [m.day_out(x) for x in m.days], "flagged30": len(m.flagged30())}


def day_detail(m: HotelModel, k: str) -> dict | None:
    x = m.by_key.get(k)
    if not x or x["i"] < 0:
        return None
    rn = m.rate_of(x)
    hotels = [{"name": c["name"], "rate": x["comp"][j], "score": c["score"], "me": False} for j, c in enumerate(m.comp)]
    hotels.append({"name": "You", "rate": rn, "score": m.cfg["score"], "me": True})
    hotels.sort(key=lambda h: -h["rate"])
    rts = [{"name": r["name"], "cap": r["cap"], "otb": x["split"][j], "left": r["cap"] - x["split"][j], "bar": rn + r["diff"]} for j, r in enumerate(m.rt)]
    upgrade = ""
    if x["split"][0] >= m.rt[0]["cap"] - 2 and len(m.rt) > 1:
        upgrade = f"{m.rt[0]['name']} is nearly full: sell upgrades to {m.rt[1]['name']} at ₹999."
    return {
        "day": m.day_out(x),
        "year": x["d"].year,
        "context": ", ".join(e["name"] for e in x["evs"]) or ("Peak day of week" if x["hi"] else "No event"),
        "calc": {"median": x["median"], "score_rank": m.score_rank, "score_rank_label": ordn(m.score_rank), "pos_adj": m.pos_adj,
                 "df": x["df"], "pace": x["pace"], "pace_adj": x["pace_adj"], "floor": m.floor, "ceil": m.ceil,
                 "remaining": max(0, x["fc"] - x["otb"])},
        "roomtypes": rts, "upgrade_note": upgrade, "compset": hotels,
        "parity": [{"channel": c, "rate": v, "below": c != "Direct" and v < x["parity"]["Direct"]} for c, v in x["parity"].items()] if x["i"] < 14 else None,
    }


def pace(m: HotelModel) -> dict:
    ms = []
    for y, mm in m.months:
        a = m.month_agg(y, mm)
        a["pace"] = a["otb"] / a["stly"] - 1 if a["stly"] else 0
        a["fc_vs_bud"] = a["fc"] - a["bud_rn"]
        ms.append(a)
    nxt = m.fut[:60]
    week = m.cfg["lead"][0] + m.cfg["lead"][1]
    return {
        "months": ms,
        "chart": {"labels": [short_d(x["d"]) for x in nxt], "fc": [x["fc"] for x in nxt], "stly": [x["stly"] for x in nxt],
                  "otb": [x["otb"] for x in nxt], "markers": [i for i, x in enumerate(nxt) if x["evs"]]},
        "pickup": m.pick,
        "lead": [{"label": LEAD_LABELS[i], "v": v} for i, v in enumerate(m.cfg["lead"])],
        "lead_note": f"{pct(week)} of guests book within a week. " + (
            "Rates for the next 7 nights matter most, so they are re-checked every 4 hours." if week >= 0.45
            else "Guests book early here, so set peak-season rates and restrictions 30 to 60 days ahead."),
    }


def compset(m: HotelModel) -> dict:
    d14 = m.fut[:14]
    days = []
    for x in d14:
        r = m.rate_of(x)
        rank = sorted(x["comp"] + [r], reverse=True).index(r) + 1
        days.append({"k": x["k"], "label": fmt_d(x["d"]), "short": short_d(x["d"]),
                     "demand_note": x["evs"][0]["name"] if x["evs"] else ("Peak day" if x["hi"] else ""),
                     "has_event": bool(x["evs"]), "rate": r, "rec": x["rec"], "median": x["median"], "min": x["min"], "max": x["max"],
                     "comp": x["comp"], "rank": rank, "parity": x["parity"]})
    where = "just above" if m.pos_adj > 1 else "below" if m.pos_adj < 0.97 else "just under"
    return {
        "days": days, "hotels": [{"name": c["name"], "score": c["score"]} for c in m.comp], "my_score": m.cfg["score"],
        "channels": CHANNEL_NAMES, "roomtype": m.rt[0]["name"],
        "rank_note": f"Rank 1 is the most expensive. You have the {ordn(m.score_rank)} best review score in this set, so the target sits {where} the median, and higher when demand is strong.",
    }


def channels(m: HotelModel) -> dict:
    rn = jr(m.cap * 30 * 0.68)
    rows = []
    for c in m.channels:
        cost = eff(c)
        rows.append({**c, "gst": c["comm"] * 0.18 if c["adr"] <= 7500 else 0, "cost": cost, "net": c["adr"] * (1 - cost),
                     "rn": jr(rn * c["share"]), "claimable": bool(c["comm"]) and c["adr"] > 7500, "low_fee": c["comm"] <= 0.02})
    gross = sum(c["rn"] * c["adr"] for c in rows)
    cost_total = sum(c["rn"] * c["adr"] * c["cost"] for c in rows)
    gst_total = sum(c["rn"] * c["adr"] * c["gst"] for c in rows)
    ota = sorted([c for c in rows if c["comm"] >= 0.15], key=lambda c: -c["share"])[0]
    dr = next(c for c in rows if c["n"] == "Direct website")
    shift = jr(rn * 0.05)
    save = shift * (ota["adr"] * ota["cost"] - dr["adr"] * dr["cost"])
    low = [c for c in rows if c["low_fee"]]
    return {"rows": rows, "cost_total": cost_total, "cost_share": cost_total / gross if gross else 0, "gst_total": gst_total,
            "low_share": sum(c["share"] for c in low), "low_names": ", ".join(c["n"].lower() for c in low),
            "ota_name": ota["n"], "save": save, "direct_gain": dr["net"] - ota["net"]}


def group_calc(m: HotelModel, g: dict) -> dict:
    nights, t_group, t_disp, t_fnb = [], 0, 0, 0
    arr = date.fromisoformat(g["arr"])
    for n in range(g["nights"]):
        x = m.by_key.get((arr + timedelta(days=n)).isoformat())
        if not x:
            continue
        avail = max(0, m.cap - g["rooms"])
        disp = max(0, x["fc"] - avail)
        rate = x["rec"] if x["applied"] else max(x["cur"], x["rec"])
        disp_rev, grp_rev, fnb = disp * rate, g["rooms"] * g["rate"], g["rooms"] * g["fnb"]
        t_group += grp_rev
        t_disp += disp_rev
        t_fnb += fnb
        nights.append({"label": fmt_d(x["d"]), "fc": x["fc"], "avail": avail, "disp": disp, "rate": rate, "disp_rev": disp_rev, "grp_rev": grp_rev})
    fnb_profit = t_fnb * 0.35
    net = t_group + fnb_profit - t_disp
    min_rate = max(0, math.ceil(((t_disp - fnb_profit) / (g["rooms"] * len(nights))) / 100) * 100) if nights else 0
    if net > t_group * 0.15:
        verdict = ["good", "Accept", "The group adds revenue even after the rooms it takes from regular guests."]
    elif net > 0:
        verdict = ["warn", "Counter-offer", f"Only a small gain. Counter at {inr(max(min_rate + 500, g['rate'] + 500))} or offer softer dates."]
    else:
        verdict = ["bad", "Decline or re-quote", f"At {inr(g['rate'])} you lose money. Break-even rate is {inr(max(min_rate, m.floor))}."]
    return {"input": g, "nights": nights, "t_group": t_group, "fnb_profit": fnb_profit, "t_disp": t_disp, "net": net, "min_rate": min_rate,
            "verdict": {"tone": verdict[0], "title": verdict[1], "text": verdict[2]},
            "options": [{"k": x["k"], "label": fmt_d(x["d"]) + (" · " + x["evs"][0]["name"] if x["evs"] else "")} for x in m.fut[:75]],
            "cap": m.cap}


def leak(m: HotelModel) -> dict:
    L = m.leaks()
    month_keys = []
    for x in m.hist:
        mk = (x["d"].year, x["d"].month)
        if mk not in month_keys:
            month_keys.append(mk)
    month_keys = month_keys[-4:]

    def label(y, mm):
        if (y, mm) == (m.today.year, m.today.month):
            return f"{MON[mm - 1]} 1–{m.today.day - 1}"
        return MON[mm - 1]

    def by(t, y, mm):
        return sum(x["loss"] for x in m.hist if x["type"] == t and x["d"].year == y and x["d"].month == mm)

    top = sorted(L["cheap"] + L["high"], key=lambda x: -x["loss"])[:10]
    g_n = L["g_n"]
    if not g_n:
        g_dates = ""
    elif len(g_n) == 1:
        g_dates = fmt_d(g_n[0]["d"])
    else:
        g_dates = f"{g_n[0]['d'].day}{' & ' if len(g_n) == 2 else ' to '}{g_n[-1]['d'].day} {MON[g_n[-1]['d'].month - 1]}"
    pg, ag, dr = m.cfg["past_group"], L["ag"], L["dir"]
    return {
        "period": f"{fmt_d(m.hist[0]['d'])} to {fmt_d(m.hist[-1]['d'])}", "nights": len(m.hist),
        "total": L["total"], "revenue": L["revenue"],
        "parts": [["Sold too cheap", L["cheap_l"]], ["Priced too high", L["high_l"]], ["OTA cheaper than website", L["parity"]], ["Group below value", L["gl"]]],
        "cards": [
            {"amt": L["cheap_l"], "title": f"Sold too cheap · {len(L['cheap'])} nights", "text": "The hotel filled up weeks early at its usual rate while the market was paying more."},
            {"amt": L["high_l"], "title": f"Priced too high · {len(L['high'])} nights", "text": "Rooms stayed empty while the rate sat well above the compset and demand was soft."},
            {"amt": L["parity"], "title": f"OTA cheaper than website · {m.cfg['parity_bookings']} bookings",
             "text": f"Guests booked on Agoda because it showed ₹350 less than your website. Each one cost {pct(eff(ag)) if ag else '—'} of the room rate"
                     f"{' in commission and GST' if ag and ag['adr'] <= 7500 else ' in commission'} instead of {pct(eff(dr)) if dr else '—'}."},
            {"amt": L["gl"], "title": f"Group below value · {pg['name']}",
             "text": f"{pg['rooms']} rooms at {inr(pg['rate'])} on {g_dates}. The block pushed out {L['gd']} room nights of regular guests who would have paid more."},
        ],
        "worst": [{"label": fmt_d(x["d"]), "event": x["evs"][0]["name"] if x["evs"] else None, "type": x["type"], "story": x["story"],
                   "rate": x["rate"], "opt": x["opt"], "loss": x["loss"]} for x in top],
        "by_month": {"labels": [label(y, mm) for y, mm in month_keys], "cheap": [by("cheap", y, mm) for y, mm in month_keys], "high": [by("high", y, mm) for y, mm in month_keys]},
    }


def reputation(m: HotelModel) -> dict:
    cfg = m.cfg
    resp = ["96%", "88%", "41%", "92%", "63%", "70%"]
    rt = ["2 hr", "1 day", "4 days", "6 hr", "2 days", "1 day"]
    base = [{"name": "You", "mine": True, "g": cfg["score"]}] + [{"name": c["name"], "mine": False, "g": c["score"]} for c in m.comp]
    scores = [{**s, "mmt": round(s["g"] - 0.2 + ((i * 7) % 3) * 0.1, 1), "bk": round(s["g"] * 2 - 0.2, 1), "ag": round(s["g"] * 2 - 0.4, 1),
               "resp": resp[i % 6], "rt": rt[i % 6]} for i, s in enumerate(base)]
    return {"reviews": m.state.reviews, "pending": m.pending_reviews(), "themes": cfg["themes"], "theme_note": cfg["theme_note"], "scores": scores}


def summary(m: HotelModel) -> dict:
    fl = m.flagged30()
    return {"leak": m.leaks()["total"], "alerts": len(fl), "upside": sum(m.impact(x) for x in fl if x["rec"] > x["cur"]),
            "occ7": sum(x["otb"] for x in m.fut[:7]) / (7 * m.cap), "reviews": m.pending_reviews(), "parity": m.parity_issues(), "cap": m.cap}
