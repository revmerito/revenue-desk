import { useState } from "react";
import { useAuth } from "../lib/auth";
import { api, useDayDrawer, useHotel, useHotelAction, useHotelQuery } from "../lib/hotel";
import { inr, pct } from "../lib/format";
import type { CalendarData, Day } from "../lib/types";
import { PageHead, Q } from "../components/Ui";

const bucket = (o: number) => (o < 0.45 ? 1 : o < 0.6 ? 2 : o < 0.75 ? 3 : o < 0.9 ? 4 : 5);
const SCALE: [string, string][] = [["<45%", "d1"], ["45–60%", "d2"], ["60–75%", "d3"], ["75–90%", "d4"], ["90%+", "d5"]];
const key = (y: number, m: number, d: number) => `${y}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;

export default function Calendar() {
  const { meta } = useHotel();
  const { user } = useAuth();
  const q = useHotelQuery<CalendarData>("calendar");
  const [mode, setMode] = useState<"rec" | "otb">("rec");
  const drawer = useDayDrawer();
  const applyAll = useHotelAction((hid) => api.post(`/hotels/${hid}/rates/apply-recommendations`));
  const cap = meta.rooms;
  const n = q.data?.flagged30 ?? 0;
  return (
    <>
      <PageHead
        title="Rate calendar"
        sub="Forecast, current rate and recommendation for every night. Click a night for the full picture."
        extra={user?.can.price ? (
          <button className="btn primary" disabled={!n || applyAll.isPending} onClick={() => applyAll.mutate(undefined)}>
            Apply {n} recommendations (next 30 days)
          </button>
        ) : null}
      />
      <div className="cal-head">
        <div className="seg" role="group" aria-label="Colour by">
          <button aria-pressed={mode === "rec"} onClick={() => setMode("rec")}>Colour by forecast</button>
          <button aria-pressed={mode === "otb"} onClick={() => setMode("otb")}>Colour by on the books</button>
        </div>
        <div className="scale">
          {SCALE.map(([l, c]) => <span key={l}><i style={{ background: `var(--${c})` }} /> {l}</span>)}
          <span><span className="evd" /> event</span>
          <span><b className="up">↑</b>/<b className="down">↓</b> recommended rate (gap 5%+)</span>
        </div>
      </div>
      <Q q={q}>
        {(d) => {
          const byKey = Object.fromEntries(d.days.map((x) => [x.k, x])) as Record<string, Day>;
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
                        if (x.i < 0)
                          return (
                            <div className="cell past" key={dd}>
                              <div className="dn">{dd}</div>
                              <div className="occ">{pct(x.otb / cap)}</div>
                              <div className="rate">{inr(x.actual_adr)} ADR</div>
                            </div>
                          );
                        const o = mode === "otb" ? x.otb / cap : x.demand;
                        return (
                          <button className={`cell b${bucket(o)}`} key={dd} onClick={() => drawer.open(x.k)} aria-label={`${x.label}, forecast ${pct(x.demand)}`}>
                            <div className="dn"><span>{dd}</span>{x.events.length ? <span className="evd" title={x.events.join(", ")} /> : null}</div>
                            <div className="occ">{pct(o)}</div>
                            <div className="rate">{inr(x.rate)}</div>
                            {x.flagged && <span className={`rec ${x.gap > 0 ? "upr" : "dnr"}`}>{x.gap > 0 ? "↑" : "↓"} {inr(x.rec)}</span>}
                            <div className="tags">
                              {x.restr && <span className="t">{x.restr_applied ? "MLOS set" : "MLOS?"}</span>}
                              {x.parity_issue && <span className="t bad">parity</span>}
                              {x.applied && <span className="t">applied</span>}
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
    </>
  );
}
