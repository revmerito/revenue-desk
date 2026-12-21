import { useNavigate } from "react-router-dom";
import { useDayDrawer, useHotel, useHotelQuery } from "../lib/hotel";
import { inrN, lakh, pct, pctN, sgn } from "../lib/format";
import type { TodayData } from "../lib/types";
import { Cmp, Empty, PageHead, Pill, Q } from "../components/Ui";

const SEV = { bad: "var(--bad)", warn: "var(--warn)", info: "var(--chart-a)" };

export default function Today() {
  const { hid, meta } = useHotel();
  const q = useHotelQuery<TodayData>("today");
  const nav = useNavigate();
  const drawer = useDayDrawer();
  return (
    <>
      <PageHead title="Today" sub={`${meta.name} · what changed overnight and what to look at`} />
      <Q q={q}>
        {(d) => {
          const pts = (x: number) => Math.round(x * 100) + " pts";
          const m = d.mtd, ly = d.stly, b = d.budget;
          const bRevpar = b?.occ != null && b?.adr != null ? b.occ * b.adr : null;
          return (
            <>
              {!d.has_bookings && (
                <Empty
                  title="No bookings synced yet"
                  text="Today fills from the bookings and rates in STAAH. Nothing on this page is estimated."
                  steps={d.freshness.connected
                    ? ["Run a sync on Hotel settings → Data sources", "Pull 12 to 24 months of history for same-time-last-year"]
                    : [...(meta.staah_max_id ? [] : ["Enter the STAAH Max ID on Hotel settings → Property"]),
                      "Sign in to STAAH once on Connect STAAH (left menu); one login covers every hotel",
                      "Discover & import the properties, or set this hotel's propid and press Use group login on Data sources"]}
                  action={["Open data sources", "settings?tab=sources"]}
                />
              )}
              <div className="grid kpis">
                <div className="panel kpi"><div className="label">Occupancy · {d.month} MTD</div><div className="val">{pctN(m?.occ)}</div>
                  <div className="cmp"><span>vs STLY <Cmp a={m?.occ} b={ly?.occ} f={pts} /></span><span>vs budget <Cmp a={m?.occ} b={b?.occ} f={pts} /></span></div></div>
                <div className="panel kpi"><div className="label">ADR · {d.month} MTD</div><div className="val">{inrN(m?.adr)}</div>
                  <div className="cmp"><span>vs STLY <Cmp a={m?.adr} b={ly?.adr} f={inrN} /></span><span>vs budget <Cmp a={m?.adr} b={b?.adr} f={inrN} /></span></div></div>
                <div className="panel kpi"><div className="label">RevPAR · {d.month} MTD</div><div className="val">{inrN(m?.revpar)}</div>
                  <div className="cmp"><span>vs STLY <Cmp a={m?.revpar} b={ly?.revpar} f={inrN} /></span><span>vs budget <Cmp a={m?.revpar} b={bRevpar} f={inrN} /></span></div></div>
                <div className="panel kpi"><div className="label">Room revenue · {d.month} MTD</div><div className="val">{m ? lakh(m.revenue) : "—"}</div>
                  <div className="cmp"><span>{m ? `${m.rooms} room nights` : "month starts today"}</span></div></div>
                <div className="panel kpi"><div className="label">Pickup · last 24 hours</div><div className="val">{sgn(d.pickup1)}{d.pickup1} RN</div>
                  <div className="cmp"><span>7 days: {sgn(d.pickup7)}{d.pickup7} RN</span></div></div>
              </div>
              {!d.cap && d.has_bookings && <p className="note">Occupancy and RevPAR need room counts: Hotel settings → Room types.</p>}
              <div className="grid two">
                <div className="panel">
                  <h2>Look at <small>from your bookings and rates</small></h2>
                  <div className="list">
                    {d.actions.length === 0 && <p className="note">Nothing needs attention right now.</p>}
                    {d.actions.map((a) => (
                      <div className="action" key={a.title}>
                        <span className="sev" style={{ background: SEV[a.sev] }} />
                        <div><b>{a.title}</b><small>{a.sub}</small></div>
                        <div className="imp">
                          <button className="btn small" style={{ marginTop: 4 }} onClick={() => nav(`/h/${hid}/${a.cta[1]}`)}>{a.cta[0]}</button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="grid" style={{ alignContent: "start" }}>
                  <div className="panel">
                    <h2>Next 14 nights <small>on the books and rate loaded in STAAH</small></h2>
                    <div className="tbl-wrap">
                      <table>
                        <thead><tr><th>Night</th><th>On books</th><th>Occ</th><th>7-day pickup</th><th>Rate</th><th>Rooms left</th></tr></thead>
                        <tbody>
                          {d.next14.map((x) => (
                            <tr key={x.k}>
                              <td>
                                <button className="linkbtn" onClick={() => drawer.open(x.k)}>{x.label}</button>
                                {x.events.length ? <> <Pill tone="warn">event</Pill></> : null}
                                {x.tags.map((t) => <span key={t}> <Pill>{t}</Pill></span>)}
                              </td>
                              <td>{x.otb}{d.cap ? `/${d.cap}` : ""}</td>
                              <td>{pctN(x.occ)}</td>
                              <td className={x.p7 > 0 ? "up" : x.p7 < 0 ? "down" : ""}>{sgn(x.p7)}{x.p7}</td>
                              <td>{inrN(x.bar)}</td>
                              <td>{x.avail ?? "—"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                  <div className="panel">
                    <h2>{d.next_month.label} pace <small>room nights on books</small></h2>
                    <div className="mini" style={{ gridTemplateColumns: "repeat(3,minmax(0,1fr))" }}>
                      <div><b>{d.next_month.otb}</b><span>On books</span></div>
                      <div><b>{d.next_month.stly ?? "—"}</b><span>Same time last year</span></div>
                      <div>
                        {d.next_month.stly ? (
                          <b className={d.next_month.otb >= d.next_month.stly ? "up" : "down"}>
                            {sgn(d.next_month.otb - d.next_month.stly)}{pct(d.next_month.otb / d.next_month.stly - 1)}
                          </b>
                        ) : <b>—</b>}
                        <span>Pace</span>
                      </div>
                    </div>
                    {d.next_month.stly == null && <p className="note" style={{ marginTop: 8 }}>Last year appears after a history pull (Data sources).</p>}
                  </div>
                </div>
              </div>
            </>
          );
        }}
      </Q>
    </>
  );
}
