import { useNavigate } from "react-router-dom";
import { useDayDrawer, useHotel, useHotelQuery } from "../lib/hotel";
import { inr, lakh, pct, sgn } from "../lib/format";
import type { TodayData } from "../lib/types";
import { Cmp, PageHead, Pill, Q } from "../components/Ui";

const SEV = { bad: "var(--bad)", warn: "var(--warn)", info: "var(--chart-a)" };

export default function Today() {
  const { hid, meta } = useHotel();
  const q = useHotelQuery<TodayData>("today");
  const nav = useNavigate();
  const drawer = useDayDrawer();
  const cap = meta.rooms;
  return (
    <>
      <PageHead title="Today" sub={`${meta.name} · what changed overnight and what to do about it`} />
      <Q q={q}>
        {(d) => {
          const k = d.kpis;
          const pts = (x: number) => Math.round(x * 100) + " pts";
          return (
            <>
              <div className="grid kpis">
                <div className="panel kpi"><div className="label">Occupancy · {k.month} MTD</div><div className="val">{pct(k.mtd_occ)}</div>
                  <div className="cmp"><span>vs STLY <Cmp a={k.mtd_occ} b={k.stly_occ} f={pts} /></span><span>vs budget <Cmp a={k.mtd_occ} b={k.bud_occ} f={pts} /></span></div></div>
                <div className="panel kpi"><div className="label">ADR · {k.month} MTD</div><div className="val">{inr(k.mtd_adr)}</div>
                  <div className="cmp"><span>vs STLY <Cmp a={k.mtd_adr} b={k.stly_adr} f={inr} /></span><span>vs budget <Cmp a={k.mtd_adr} b={k.bud_adr} f={inr} /></span></div></div>
                <div className="panel kpi"><div className="label">RevPAR · {k.month} MTD</div><div className="val">{inr(k.mtd_revpar)}</div>
                  <div className="cmp"><span>vs STLY <Cmp a={k.mtd_revpar} b={k.stly_revpar} f={inr} /></span></div></div>
                <div className="panel kpi"><div className="label">{k.month} forecast vs budget</div><div className="val">{lakh(k.fc_rev)}</div>
                  <div className="cmp"><span>budget {lakh(k.bud_rev)}</span><Cmp a={k.fc_rev} b={k.bud_rev} f={lakh} /></div></div>
                <div className="panel kpi"><div className="label">Pickup · last 24 hours</div><div className="val">+{k.pickup1} RN</div>
                  <div className="cmp"><span>7 days: +{k.pickup7} RN</span></div></div>
              </div>
              <div className="grid two">
                <div className="panel">
                  <h2>Actions <small>ranked by money at stake</small></h2>
                  <div className="list">
                    {d.actions.map((a) => (
                      <div className="action" key={a.title}>
                        <span className="sev" style={{ background: SEV[a.sev] }} />
                        <div><b>{a.title}</b><small>{a.sub}</small></div>
                        <div className="imp">
                          {a.impact ? <>+{lakh(a.impact)}<small style={{ display: "block" }}>est. revenue</small></> : null}
                          <button className="btn small" style={{ marginTop: 4 }} onClick={() => nav(`/h/${hid}/${a.cta[1]}`)}>{a.cta[0]}</button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="grid" style={{ alignContent: "start" }}>
                  <div className="panel">
                    <h2>Next 14 nights <small>on books vs forecast</small></h2>
                    <div className="tbl-wrap">
                      <table>
                        <thead><tr><th>Night</th><th>OTB</th><th>Fcst</th><th>BAR</th><th>Rec</th></tr></thead>
                        <tbody>
                          {d.next14.map((x) => (
                            <tr key={x.k}>
                              <td><button className="linkbtn" onClick={() => drawer.open(x.k)}>{x.label}</button>{x.events.length ? <> <Pill tone="warn">event</Pill></> : null}</td>
                              <td>{x.otb}/{cap}</td>
                              <td>{pct(x.demand)}</td>
                              <td>{inr(x.rate)}</td>
                              <td>{x.flagged ? <Pill tone={x.rec > x.cur ? "good" : "bad"}>{inr(x.rec)}</Pill> : <Pill>ok</Pill>}</td>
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
                      <div><b>{d.next_month.stly}</b><span>Same time last year</span></div>
                      <div>
                        <b className={d.next_month.otb >= d.next_month.stly ? "up" : "down"}>
                          {sgn(d.next_month.otb - d.next_month.stly)}{d.next_month.stly ? Math.round((d.next_month.otb / d.next_month.stly - 1) * 100) : 0}%
                        </b>
                        <span>Pace</span>
                      </div>
                    </div>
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
