import { useState } from "react";
import { useDayDrawer, useHotelQuery } from "../lib/hotel";
import { inr, pct } from "../lib/format";
import type { CalendarData, Day } from "../lib/types";
import { Empty, PageHead, Q } from "../components/Ui";

const bucket = (o: number) => (o < 0.45 ? 1 : o < 0.6 ? 2 : o < 0.75 ? 3 : o < 0.9 ? 4 : 5);
const SCALE: [string, string][] = [["<45%", "d1"], ["45–60%", "d2"], ["60–75%", "d3"], ["75–90%", "d4"], ["90%+", "d5"]];
const key = (y: number, m: number, d: number) => `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

export default function Calendar() {
  const q = useHotelQuery<CalendarData>("calendar");
  const [mode, setMode] = useState<"otb" | "p7">("otb");
  const drawer = useDayDrawer();
  return (
    <>
      <PageHead title="Rate calendar" sub="On the books, rate loaded in STAAH and restrictions for every night. Click a night for the detail." />
      <div className="cal-head">
        <div className="seg" role="group" aria-label="Colour by">
          <button aria-pressed={mode === "otb"} onClick={() => setMode("otb")}>Colour by on the books</button>
          <button aria-pressed={mode === "p7"} onClick={() => setMode("p7")}>Colour by 7-day pickup</button>
        </div>
        <div className="scale">
          {mode === "otb" ? SCALE.map(([l, c]) => <span key={l}><i style={{ background: `var(--${c})` }} /> {l}</span>) : <span>darker = more rooms picked up in the last 7 days</span>}
          <span><span className="evd" /> event</span>
        </div>
      </div>
      <Q q={q}>
        {(d) => {
          if (!d.days.some((x) => x.bar != null || x.otb))
            return <Empty title="No rates or bookings yet" text="The calendar shows what is loaded in STAAH. Connect STAAH and run a rates sync." action={["Open data sources", "settings?tab=sources"]} />;
          const byKey = Object.fromEntries(d.days.map((x) => [x.k, x])) as Record<string, Day>;
          const maxP7 = Math.max(1, ...d.days.map((x) => x.p7));
          const colour = (x: Day) => (mode === "otb" ? (x.occ == null ? 0 : bucket(x.occ)) : x.p7 <= 0 ? 1 : Math.min(5, 1 + Math.ceil((x.p7 / maxP7) * 4)));
          return (
            <div className="grid half">
              {d.months.map(({ y, m, label, otb }) => {
                const off = (new Date(y, m - 1, 1).getDay() + 6) % 7, nd = new Date(y, m, 0).getDate();
                return (
                  <div className="panel" key={label}>
                    <h2>{label} <small>{otb} room nights on books</small></h2>
                    <div className="cal">
                      {["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((w) => <div className="dow" key={w}>{w}</div>)}
                      {Array.from({ length: off }, (_, i) => <div className="cell blank" key={"b" + i} />)}
                      {Array.from({ length: nd }, (_, i) => {
                        const dd = i + 1, x = byKey[key(y, m, dd)];
                        if (!x) return <div className="cell past" key={dd}><div className="dn">{dd}</div></div>;
                        if (x.past)
                          return (
                            <div className="cell past" key={dd}>
                              <div className="dn">{dd}</div>
                              <div className="occ">{x.occ == null ? `${x.otb} RN` : pct(x.occ)}</div>
                              <div className="rate">{x.adr ? `${inr(x.adr)} ADR` : ""}</div>
                            </div>
                          );
                        const c = colour(x);
                        return (
                          <button className={`cell ${c ? "b" + c : ""}`} key={dd} onClick={() => drawer.open(x.k)} aria-label={`${x.label}, ${x.otb} rooms on books`}>
                            <div className="dn"><span>{dd}</span>{x.events.length ? <span className="evd" title={x.events.join(", ")} /> : null}</div>
                            <div className="occ">{mode === "p7" ? `+${x.p7}` : x.occ == null ? `${x.otb} RN` : pct(x.occ)}</div>
                            <div className="rate">{x.bar != null ? inr(x.bar) : "—"}</div>
                            <div className="tags">
                              {x.tags.map((t) => <span className={`t ${t === "Stop sell" ? "bad" : ""}`} key={t}>{t}</span>)}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          );
        }}
      </Q>
      <p className="note">Rate = lowest base-room rate loaded in STAAH for that night. Revenue Desk only reads from STAAH; rate changes are made in STAAH until one-click apply is switched on.</p>
    </>
  );
}
