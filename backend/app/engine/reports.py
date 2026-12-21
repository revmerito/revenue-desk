"""Reports as structured documents (sections of blocks with typed cells).

The frontend renders them, and the same structure feeds CSV export. Cell shapes:
  plain str / number
  {"inr": n} {"lakh": n} {"pct": f}
  {"vp": [a, b]}     % change of a vs b, coloured
  {"vpt": [a, b]}    point change of two ratios, coloured
  {"delta": n, "fmt": "int"|"inr"}   signed, coloured
  {"pill": text, "tone": good|warn|bad|n}
  {"text": s, "note": s2}            main text with a muted second line
"""

from __future__ import annotations

import calendar
from datetime import timedelta

from .core import HotelModel, eff
from .fmt import MON, MONTH_FULL, fmt_d, inr, jr, lakh, pct, plural, sgn

REPORTS = [
    ["flash", "Daily flash", "Yesterday, month to date, next 7 nights"],
    ["pickup", "Pickup report", "Next 30 nights, 1 and 7 day pickup"],
    ["pace", "Pace & forecast", "Months ahead vs last year and budget"],
    ["owner", "Monthly owner report", "Last month, full month"],
    ["cancel", "Cancellations & no-shows", "Last 30 days by channel"],
    ["index", "Compset index", "MPI, ARI, RGI for the last 8 weeks"],
    ["ratelog", "Rate change log", "Every price change and who made it"],
    ["schedule", "Schedule & recipients", "Who gets which report, and when"],
]

CANC = {"MakeMyTrip": [0.16, 0.03], "MakeMyTrip (myBiz)": [0.12, 0.02], "Goibibo": [0.17, 0.03], "Booking.com": [0.24, 0.04], "Agoda": [0.19, 0.03],
        "Expedia": [0.2, 0.03], "Direct website": [0.09, 0.02], "Phone & walk-in": [0.06, 0.05], "Travel agents": [0.05, 0.01],
        "Corporate contracts": [0.07, 0.02], "Travel management companies": [0.08, 0.01]}


def INR(n): return {"inr": n}
def LAKH(n): return {"lakh": n}
def PCT(n): return {"pct": n}
def VP(a, b): return {"vp": [a, b]}
def VPT(a, b): return {"vpt": [a, b]}
def PILL(t, tone="n"): return {"pill": t, "tone": tone}
def NOTE(t, n): return {"text": t, "note": n} if n else t


def row(*cells, total=False): return {"cells": list(cells), "total": total}
def table(head, rows): return {"kind": "table", "head": head, "rows": rows}
def commentary(text): return {"kind": "commentary", "text": text}
def note(text): return {"kind": "note", "text": text}
def bullets(items): return {"kind": "bullets", "items": [i for i in items if i]}
def kv(items): return {"kind": "kv", "items": [{"value": v, "label": l} for v, l in items]}
def sec(title, *blocks, sub=None): return {"title": title, "sub": sub, "blocks": list(blocks)}


def vp_text(a, b):
    if not b:
        return "—"
    d = a / b - 1
    return f"{sgn(d)}{d * 100:.1f}%"


def ev_note(x):
    return x["evs"][0]["name"] if x["evs"] else None


def r_flash(m: HotelModel) -> list:
    y = next((x for x in m.days if x["i"] == -1), None)
    if not y:
        return [sec("Summary", note("The month started today, so there is no month-to-date data yet."))]
    cap, b = m.cap, m.budget(m.today.month)
    adr = y["actual_adr"]
    rev = y["otb"] * adr
    ly_r, ly_adr = y["stly"], jr(adr * 0.95)
    ly_rev = ly_r * ly_adr
    bud_r = jr(cap * b["occ"])
    bud_rev = bud_r * b["adr"]
    nd = len(m.past)
    ml_rev = m.stly_occ * nd * cap * m.stly_adr
    mb_rev = m.bud_occ * nd * cap * m.bud_adr
    pm = []
    for yy, mm in m.months:
        f = [x for x in m.fut if x["d"].year == yy and x["d"].month == mm]
        pm.append({"l": f"{MON[mm - 1]} {yy}", "p": sum(x["p1"] for x in f), "rev": sum(x["p1"] * m.rate_of(x) for x in f)})
    fl = m.flagged30()
    since = m.today - timedelta(days=1)
    recent = [l for l in m.log if l["when"].date() >= since]
    lead = [f"Yesterday {y['otb']} of {cap} rooms sold ({pct(y['otb'] / cap)}) at {inr(adr)} ADR, {'ahead of' if rev >= bud_rev else 'behind'} budget by {inr(abs(rev - bud_rev))}.",
            f"Month to date RevPAR is {inr(m.mtd_revpar)}, {'above' if m.mtd_revpar >= m.bud_occ * m.bud_adr else 'below'} budget."]
    if fl:
        lead.append(f"{len(fl)} nights in the next 30 days are priced away from the market.")
    restr_n = len([x for x in m.fut if x["restr"] and not x["restr_applied"]])
    par = m.parity_issues()
    reviews = m.state.reviews
    avg = sum(r["stars"] for r in reviews) / len(reviews) if reviews else 0
    mon = MON[m.today.month - 1]
    return [
        sec("Summary", commentary(" ".join(lead))),
        sec("Yesterday", table(["Metric", "Actual", "Same day last year", "vs LY", "Budget", "vs budget"], [
            row("Rooms sold", y["otb"], ly_r, VP(y["otb"], ly_r), bud_r, VP(y["otb"], bud_r)),
            row("Occupancy", PCT(y["otb"] / cap), PCT(ly_r / cap), VPT(y["otb"] / cap, ly_r / cap), PCT(b["occ"]), VPT(y["otb"] / cap, b["occ"])),
            row("ADR", INR(adr), INR(ly_adr), VP(adr, ly_adr), INR(b["adr"]), VP(adr, b["adr"])),
            row("RevPAR", INR(rev / cap), INR(ly_rev / cap), VP(rev, ly_rev), INR(bud_rev / cap), VP(rev, bud_rev)),
            row("Room revenue", INR(rev), INR(ly_rev), VP(rev, ly_rev), INR(bud_rev), VP(rev, bud_rev), total=True)]), sub=fmt_d(y["d"])),
        sec("Month to date", table(["Metric", "Actual", "Last year", "vs LY", "Budget", "vs budget"], [
            row("Room nights", m.mtd_rn, jr(m.stly_occ * nd * cap), VP(m.mtd_rn, m.stly_occ * nd * cap), jr(m.bud_occ * nd * cap), VP(m.mtd_rn, m.bud_occ * nd * cap)),
            row("Occupancy", PCT(m.mtd_occ), PCT(m.stly_occ), VPT(m.mtd_occ, m.stly_occ), PCT(m.bud_occ), VPT(m.mtd_occ, m.bud_occ)),
            row("ADR", INR(m.mtd_adr), INR(m.stly_adr), VP(m.mtd_adr, m.stly_adr), INR(m.bud_adr), VP(m.mtd_adr, m.bud_adr)),
            row("RevPAR", INR(m.mtd_revpar), INR(ml_rev / (nd * cap)), VP(m.mtd_rev, ml_rev), INR(mb_rev / (nd * cap)), VP(m.mtd_rev, mb_rev)),
            row("Room revenue", LAKH(m.mtd_rev), LAKH(ml_rev), VP(m.mtd_rev, ml_rev), LAKH(mb_rev), VP(m.mtd_rev, mb_rev), total=True)]),
            sub=f"1 to {m.today.day - 1} {mon}"),
        sec("Pickup in the last 24 hours", table(["Stay month", "Room nights", "Revenue"],
            [row(z["l"], "+" + str(z["p"]), INR(z["rev"])) for z in pm] +
            [row("Total", "+" + str(sum(z["p"] for z in pm)), INR(sum(z["rev"] for z in pm)), total=True)])),
        sec("Next 7 nights", table(["Night", "On books", "Occupancy", "Forecast", "Your rate", "Compset median", "Action"],
            [row(NOTE(fmt_d(x["d"]), ev_note(x)), f"{x['otb']}/{cap}", PCT(x["otb"] / cap), PCT(x["demand"]), INR(m.rate_of(x)), INR(x["median"]),
                 PILL(f"{'Raise' if x['rec'] > x['cur'] else 'Lower'} to {inr(x['rec'])}", "good" if x["rec"] > x["cur"] else "bad") if m.flagged(x) else PILL("Hold"))
             for x in m.fut[:7]])),
        sec("Rate changes since yesterday",
            *([table(["When", "Night", "From", "To", "By"], [row(_when(l), fmt_d(m.by_key[l["k"]]["d"]) if l["k"] in m.by_key else l["k"], INR(l["from"]), INR(l["to"]), l["by"]) for l in recent[:8]])]
              + ([note(f"and {len(recent) - 8} more in the rate change log")] if len(recent) > 8 else []) if recent else [note("No changes.")]),
            sub=f"{len(recent)} changes"),
        sec("Guests", kv([[len(reviews), "new reviews"], [f"{avg:.1f} ★", "average of new reviews"], [m.pending_reviews(), "waiting for a manager"], [m.cfg["score"], "Google rating"]])),
        sec("Alerts", bullets([
            f"{len(fl)} price recommendations in the next 30 days" if fl else "",
            f"Parity: an OTA is cheaper than your website on {par} nights" if par else "",
            f"{restr_n} peak nights need a length-of-stay restriction" if restr_n else "",
            f"Group enquiry waiting: {m.group['name']}"])),
    ]


def _when(l) -> str:
    w = l["when"]
    return f"{w.day} {MON[w.month - 1]} {w.hour:02d}:{w.minute:02d}"


def r_pickup(m: HotelModel) -> list:
    d, cap = m.fut[:30], m.cap

    def s(f):
        return sum(f(x) for x in d)
    return [
        sec("Summary", commentary(f"{s(lambda x: x['p1'])} room nights picked up in 24 hours and {s(lambda x: x['p7'])} in 7 days for the next 30 nights. "
                                  f"On the books is {vp_text(s(lambda x: x['otb']), s(lambda x: x['stly']))} vs the same time last year.")),
        sec("Next 30 nights", table(["Night", "On books", "Occ", "Pickup 1 day", "Pickup 7 days", "STLY", "vs STLY", "Forecast", "Left to sell", "Your rate"],
            [row(NOTE(fmt_d(x["d"]), ev_note(x)), x["otb"], PCT(x["otb"] / cap), f"+{x['p1']}" if x["p1"] else "0", f"+{x['p7']}" if x["p7"] else "0",
                 x["stly"], {"delta": x["otb"] - x["stly"]}, x["fc"], max(0, x["fc"] - x["otb"]), INR(m.rate_of(x))) for x in d] +
            [row("Total", s(lambda x: x["otb"]), PCT(s(lambda x: x["otb"]) / (len(d) * cap)), f"+{s(lambda x: x['p1'])}", f"+{s(lambda x: x['p7'])}",
                 s(lambda x: x["stly"]), {"delta": s(lambda x: x["otb"] - x["stly"])}, s(lambda x: x["fc"]), s(lambda x: max(0, x["fc"] - x["otb"])), "", total=True)])),
    ]


def r_pace(m: HotelModel) -> list:
    ms = []
    for y, mm in m.months:
        a = m.month_agg(y, mm)
        ds = [x for x in m.days if x["d"].year == y and x["d"].month == mm]
        a["otb_rev"] = sum(x["otb"] * x["actual_adr"] if x["i"] < 0 else x["otb"] * m.rate_of(x) * 0.93 for x in ds)
        a["bud_scaled"] = a["bud_rev"] * a["shown"] / a["n_days"]
        a["bud_rns"] = jr(a["bud_rn"] * a["shown"] / a["n_days"])
        ms.append(a)

    def lbl(a):
        return NOTE(a["label"], f"to {a['last_day']}th" if a["shown"] < a["n_days"] else None)
    return [
        sec("Summary", commentary(" ".join(f"{a['label']}: forecast {lakh(a['fc_rev'])}, {'above' if a['fc_rev'] >= a['bud_scaled'] else 'below'} budget by {lakh(abs(a['fc_rev'] - a['bud_scaled']))}." for a in ms))),
        sec("Room nights", table(["Month", "On books", "STLY", "Pace", "Forecast", "Budget", "Forecast vs budget"],
            [row(lbl(a), a["otb"], a["stly"], VP(a["otb"], a["stly"]), a["fc"], a["bud_rns"], VP(a["fc"], a["bud_rns"])) for a in ms])),
        sec("Revenue", table(["Month", "On the books", "Forecast", "Budget", "Forecast vs budget", "Forecast ADR", "Forecast occupancy"],
            [row(a["label"], LAKH(a["otb_rev"]), LAKH(a["fc_rev"]), LAKH(a["bud_scaled"]), VP(a["fc_rev"], a["bud_scaled"]),
                 INR(a["fc_rev"] / a["fc"] if a["fc"] else 0), PCT(a["fc"] / (a["shown"] * m.cap) if a["shown"] else 0)) for a in ms]),
            note("Budget is pro-rated where the month is only partly shown. Forecast revenue uses the rate on the calendar today, after any accepted recommendations.")),
    ]


def _prev_month(m: HotelModel):
    y, mm = (m.today.year, m.today.month - 1) if m.today.month > 1 else (m.today.year - 1, 12)
    return y, mm


def r_owner(m: HotelModel) -> list:
    y, mm = _prev_month(m)
    O = [x for x in m.hist if x["d"].year == y and x["d"].month == mm]
    if not O:
        return [sec("Summary", note("No data for last month yet."))]
    cap, n = m.cap, len(O)
    sold = sum(x["sold"] for x in O)
    rev = sum(x["sold"] * x["rate"] for x in O)
    occ, adr = sold / (n * cap), rev / sold if sold else 0
    b = m.budget(mm)
    ly_occ, ly_adr = occ - 0.041, adr * 0.94
    ly_rev = ly_occ * n * cap * ly_adr
    bud_rev = n * cap * b["occ"] * b["adr"]
    wd = sum(r["cap"] / cap * r["diff"] for r in m.rt)
    rts = []
    for r in m.rt:
        rn = jr(sold * r["cap"] / cap)
        ra = adr + r["diff"] - wd
        rts.append({"r": r, "rn": rn, "ra": ra, "rev": rn * ra, "occ": rn / (n * r["cap"])})
    gross_raw = sum(jr(sold * c["share"]) * c["adr"] for c in m.channels)
    k = rev / gross_raw if gross_raw else 1
    ch = []
    for c in m.channels:
        rn = jr(sold * c["share"])
        g = rn * c["adr"] * k
        cost = g * eff(c)
        ch.append({"c": c, "rn": rn, "g": g, "cost": cost, "net": g - cost})
    comm = sum(x["cost"] for x in ch)
    net = rev - comm
    best = sorted(O, key=lambda x: -x["sold"] * x["rate"])[:5]
    worst = sorted(O, key=lambda x: x["sold"])[:5]
    leak_o = sum(x["loss"] for x in O)
    leak_n = len([x for x in O if x["type"]])
    w = sorted(O, key=lambda x: -x["loss"])[0]
    worst_txt = f"{fmt_d(w['d'])} ({inr(w['loss'])})" if w and w["loss"] else "none"
    name = MONTH_FULL[mm - 1]
    outlook = [m.month_agg(*m.months[0]), m.month_agg(*m.months[1])]
    return [
        sec("Headline", kv([[LAKH(rev), "Room revenue"], [PCT(occ), "Occupancy"], [INR(adr), "ADR"], [INR(rev / (n * cap)), "RevPAR"], [LAKH(net), "Net after commission + GST"]])),
        sec("Summary", commentary(
            f"{name} room revenue was {lakh(rev)}, {'ahead of' if rev >= bud_rev else 'behind'} budget by {lakh(abs(rev - bud_rev))} and {vp_text(rev, ly_rev)} vs last year. "
            f"Occupancy was {pct(occ)} at an ADR of {inr(adr)}. OTAs took {lakh(comm)} ({pct(comm / rev)} of room revenue) in commission and GST. "
            f"About {lakh(leak_o)} was left on the table on {leak_n} {plural(leak_n, 'night', 'nights')}; the worst was {worst_txt}.")),
        sec("Performance", table(["Metric", name, "Last year", "vs LY", "Budget", "vs budget"], [
            row("Room nights sold", sold, jr(ly_occ * n * cap), VP(sold, ly_occ * n * cap), jr(b["occ"] * n * cap), VP(sold, b["occ"] * n * cap)),
            row("Occupancy", PCT(occ), PCT(ly_occ), VPT(occ, ly_occ), PCT(b["occ"]), VPT(occ, b["occ"])),
            row("ADR", INR(adr), INR(ly_adr), VP(adr, ly_adr), INR(b["adr"]), VP(adr, b["adr"])),
            row("RevPAR", INR(rev / (n * cap)), INR(ly_rev / (n * cap)), VP(rev, ly_rev), INR(bud_rev / (n * cap)), VP(rev, bud_rev)),
            row("Room revenue", LAKH(rev), LAKH(ly_rev), VP(rev, ly_rev), LAKH(bud_rev), VP(rev, bud_rev), total=True)])),
        sec("By room type", table(["Room type", "Rooms", "Room nights", "Occupancy", "ADR", "Revenue", "Share"],
            [row(x["r"]["name"], x["r"]["cap"], x["rn"], PCT(x["occ"]), INR(x["ra"]), LAKH(x["rev"]), PCT(x["rev"] / rev)) for x in rts] +
            [row("Total", cap, sold, PCT(occ), INR(adr), LAKH(rev), "100%", total=True)])),
        sec("By channel, after commission and GST", table(["Channel", "Room nights", "Gross revenue", "Commission + GST", "Net revenue", "Net ADR"],
            [row(x["c"]["n"], x["rn"], LAKH(x["g"]), INR(x["cost"]) if x["cost"] else "—", LAKH(x["net"]), INR(x["net"] / x["rn"] if x["rn"] else 0)) for x in ch] +
            [row("Total", sold, LAKH(rev), INR(comm), LAKH(net), INR(net / sold if sold else 0), total=True)])),
        sec("Best and weakest nights",
            table(["Best nights", "Sold", "Rate", "Revenue"], [row(NOTE(fmt_d(x["d"]), ev_note(x)), x["sold"], INR(x["rate"]), INR(x["sold"] * x["rate"])) for x in best]),
            table(["Weakest nights", "Sold", "Rate", "Occ"], [row(NOTE(fmt_d(x["d"]), ev_note(x)), x["sold"], INR(x["rate"]), PCT(x["sold"] / cap)) for x in worst])),
        sec("Guests", kv([[m.cfg["score"], "Google rating, up 0.1 from last month"], [jr(cap * 0.9), "reviews received"], ["96%", "replied to"], ["2 hr", "median reply time"]])),
        sec("Outlook", table(["Month", "On the books", "Forecast revenue", "Budget", "vs budget"],
            [row(a["label"], f"{a['otb']} RN", LAKH(a["fc_rev"]), LAKH(a["bud_rev"] * a["shown"] / a["n_days"]), VP(a["fc_rev"], a["bud_rev"] * a["shown"] / a["n_days"])) for a in outlook])),
    ]


def r_cancel(m: HotelModel) -> list:
    rn = jr(m.cap * 30 * 0.68)
    rows = []
    for c in m.channels:
        bk = max(1, jr(rn * c["share"] / 1.8))
        cr, ns = CANC.get(c["n"], [0.1, 0.02])
        cx, no = jr(bk * cr), jr(bk * ns)
        rows.append({"c": c, "bk": bk, "cr": cr, "cx": cx, "no": no, "lost": (cx * 0.35 + no) * c["adr"] * 1.8})

    def T(k):
        return sum(r[k] for r in rows)
    worst = sorted(rows, key=lambda r: -r["cr"])[0]
    return [
        sec("Summary", commentary(f"{T('cx')} of {T('bk')} bookings were cancelled ({pct(T('cx') / T('bk'))}) and {T('no')} guests did not show up. About 35% of cancelled rooms "
                                  f"were not resold, costing an estimated {lakh(T('lost'))}. {worst['c']['n']} has the highest cancellation rate at {pct(worst['cr'])}, mostly free-cancellation rate plans.")),
        sec("By channel", table(["Channel", "Bookings", "Cancelled", "Cancel rate", "No-shows", "Revenue lost"],
            [row(r["c"]["n"], r["bk"], r["cx"], PILL(pct(r["cr"]), "bad" if r["cr"] >= 0.2 else "warn" if r["cr"] >= 0.12 else "good"), r["no"], INR(r["lost"])) for r in rows] +
            [row("Total", T("bk"), T("cx"), PCT(T("cx") / T("bk")), T("no"), INR(T("lost")), total=True)])),
        sec("What to do", bullets([f"Add a non-refundable rate at about 10% off on {worst['c']['n']}, so guests who are sure of their dates choose it.",
                                   "Charge the first night for no-shows on OTA bookings where the contract allows it.",
                                   "On peak nights, overbook by 1 to 2 rooms based on this no-show rate."])),
    ]


def r_index(m: HotelModel) -> list:
    H, cap, w = m.hist[-56:], m.cap, []
    for i in range(8):
        c = H[i * 7:i * 7 + 7]
        sold = sum(x["sold"] for x in c)
        rev = sum(x["sold"] * x["rate"] for x in c)
        occ, adr = sold / (7 * cap), rev / sold if sold else 0
        c_occ = sum(min(0.97, x["demand"] * 0.97) for x in c) / 7
        c_adr = sum(x["median"] for x in c) / 7
        mpi, ari = occ / c_occ * 100, adr / c_adr * 100
        w.append({"l": f"w/e {c[6]['d'].day} {MON[c[6]['d'].month - 1]}", "occ": occ, "adr": adr, "c_occ": c_occ, "c_adr": c_adr, "mpi": mpi, "ari": ari, "rgi": mpi * ari / 100})

    def pill(v):
        return PILL(f"{v:.0f}", "good" if v >= 100 else "warn" if v >= 95 else "bad")
    last = w[-1]
    tail = (f"Your rates sit below the compset (ARI {last['ari']:.0f}), so there is room to price up on strong nights." if last["ari"] < 100
            else f"Your rates sit above the compset (ARI {last['ari']:.0f}); watch occupancy on soft nights.")
    return [
        sec("Summary", commentary(f"Last week you took {'more' if last['rgi'] >= 100 else 'less'} than your fair share of revenue (RGI {last['rgi']:.0f}). An index of 100 means you match the compset. {tail}")),
        sec("Weekly index", table(["Week", "Your occ", "Compset occ", "MPI", "Your ADR", "Compset ADR", "ARI", "RGI"],
            [row(x["l"], PCT(x["occ"]), PCT(x["c_occ"]), pill(x["mpi"]), INR(x["adr"]), INR(x["c_adr"]), pill(x["ari"]), pill(x["rgi"])) for x in w]),
            note("MPI = occupancy index, ARI = rate index, RGI = revenue (RevPAR) index. Compset ADR comes from our rate shop. Compset occupancy is estimated; exact figures need an STR or similar benchmark subscription.")),
    ]


def r_log(m: HotelModel) -> list:
    def night(k):
        return fmt_d(m.by_key[k]["d"]) if k in m.by_key else k
    return [
        sec("Summary", commentary(f"{len(m.log)} rate changes on record. Every change is stored with who made it and why, so the owner can see what moved and when.")),
        sec("Changes", table(["When", "Night", "From", "To", "Change", "By", "Reason"],
            [row(_when(l), night(l["k"]), INR(l["from"]), INR(l["to"]), {"delta": l["to"] - l["from"], "fmt": "inr"}, l["by"], l["why"]) for l in m.log])),
    ]


def r_schedule(m: HotelModel) -> list:
    S = [["Daily flash", "Every day, 08:00", "Owner, General manager", "Email + WhatsApp"], ["Pickup report", "Every day, 07:30", "Revenue manager", "Email"],
         ["Pace & forecast", "Monday, 09:00", "Owner, General manager, Revenue manager", "Email"], ["Monthly owner report", "2nd of each month, 10:00", "Owner", "Email (PDF)"],
         ["Cancellations & no-shows", "Monday, 09:00", "Revenue manager, Front office manager", "Email"], ["Compset index", "Monday, 09:00", "Owner, Revenue manager", "Email"],
         ["Price alert", "When a night moves 10%+ from the recommendation", "Revenue manager", "WhatsApp"], ["Review alert", "When a 1 to 3 star review arrives", "General manager", "WhatsApp"]]
    return [
        sec(f"Scheduled for {m.cfg['name']}", table(["Report", "When", "Who gets it", "How"], [row(*x) for x in S])),
        sec("Recipients", table(["Role", "Sees", "Can change prices"], [
            row("Owner", "This hotel only, all reports", "No"), row("General manager", "This hotel only", "Yes"),
            row("Revenue manager", "All hotels in the portfolio", "Yes, within floor and ceiling"), row("Front office manager", "Reviews, cancellations", "No")]),
            note("Manage people and their access on the Team page.")),
    ]


def build_report(m: HotelModel, rep: str) -> dict | None:
    fns = {"flash": r_flash, "pickup": r_pickup, "pace": r_pace, "owner": r_owner, "cancel": r_cancel, "index": r_index, "ratelog": r_log, "schedule": r_schedule}
    if rep not in fns:
        return None
    t = m.today
    yday = t - timedelta(days=1)
    py, pm = _prev_month(m)
    last = calendar.monthrange(py, pm)[1]
    (y0, m0), (y3, m3) = m.months[0], m.months[-1]
    p30 = t + timedelta(days=29)
    c0 = t - timedelta(days=30)
    period = {
        "flash": f"{fmt_d(yday)} {yday.year}",
        "pickup": f"{t.day} {MON[t.month - 1]} to {p30.day} {MON[p30.month - 1]} {p30.year}",
        "pace": f"{MON[m0 - 1]} {y0} to {MON[m3 - 1]} {y3}",
        "owner": f"1 to {last} {MON[pm - 1]} {py}",
        "cancel": f"{c0.day} {MON[c0.month - 1]} to {yday.day} {MON[yday.month - 1]} {yday.year}",
        "index": f"{m.hist[-56]['d'].day} {MON[m.hist[-56]['d'].month - 1]} to {yday.day} {MON[yday.month - 1]} {yday.year}",
        "ratelog": "All changes",
        "schedule": "",
    }[rep]
    meta = next(r for r in REPORTS if r[0] == rep)
    return {"id": rep, "title": meta[1], "period": period, "generated": f"{t.day} {MON[t.month - 1]} {t.year}, 08:00", "sections": fns[rep](m)}
