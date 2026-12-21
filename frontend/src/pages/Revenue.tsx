import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useHotel, useHotelQuery } from "../lib/hotel";
import { inrN, lakh, pct, pctN, sgn } from "../lib/format";
import type { ChannelsData, PaceData } from "../lib/types";
import { BarChart, Legend, LineChart } from "../components/Charts";
import { Empty, NotYet, PageHead, Q } from "../components/Ui";

// ------------------------------------------------------------ pace & pickup
export function Pace() {
  const q = useHotelQuery<PaceData>("pace");
  return (
    <>
      <PageHead title="Pace & pickup" sub="Rooms on the books for the months ahead, how fast they are coming in, and how far ahead guests book" />
      <Q q={q}>
        {(d) => {
          const c = d.chart;
          const hi = Math.max(5, ...c.otb, ...(c.stly ?? []));
          const mxLead = Math.max(0.01, ...d.lead.map((l) => l.v));
          const mxLos = Math.max(0.01, ...d.los.map((l) => l.v));
          return (
            <>
              <div className="panel">
                <div className="tbl-wrap">
                  <table>
                    <thead><tr><th>Month</th><th>On books (RN)</th><th>Occ</th><th>Revenue</th><th>ADR</th><th>STLY (RN)</th><th>Pace</th><th>Budget (RN)</th></tr></thead>
                    <tbody>
                      {d.months.map((m) => (
                        <tr key={m.label}>
                          <td><b>{m.label}</b></td>
                          <td>{m.otb}</td>
                          <td>{pctN(m.occ)}</td>
                          <td>{lakh(m.revenue)}</td>
                          <td>{inrN(m.adr)}</td>
                          <td>{m.stly ?? "—"}</td>
                          <td>{m.pace == null ? "—" : <span className={m.pace >= 0 ? "up" : "down"}>{sgn(m.pace)}{pct(m.pace)}</span>}</td>
                          <td>{m.budget_rn ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {d.stly_note && <p className="note">{d.stly_note}</p>}
              </div>
              <div className="panel chart">
                <h2>Next 60 nights <small>rooms on the books{c.stly ? " vs same time last year" : ""}</small></h2>
                <LineChart
                  labels={c.labels}
                  series={[{ data: c.otb, color: "var(--chart-b)", area: true }, ...(c.stly ? [{ data: c.stly, color: "var(--chart-a)", dash: true }] : [])]}
                  markers={c.markers}
                  yMin={0}
                  yMax={d.cap ?? hi}
                  yFmt={(v) => String(Math.round(v))}
                />
                <Legend items={[["var(--chart-b)", "On books today"], ...(c.stly ? ([["var(--chart-a)", "Same time last year"]] as [string, string][]) : [])]} />
              </div>
              <div className="grid half">
                <div className="panel chart">
                  <h2>Daily pickup <small>room nights booked per day (future stays), cancellations below</small></h2>
                  <BarChart labels={d.pickup.map((x) => x.l)} groups={[d.pickup.map((x) => x.b), d.pickup.map((x) => -x.c)]} colors={["var(--chart-a)", "var(--bad)"]} yFmt={(v) => String(Math.round(v))} neg />
                </div>
                <div className="panel">
                  <h2>Booking window <small>{d.lead_n} bookings made in the last 180 days</small></h2>
                  {d.lead_n === 0 ? <p className="note">No bookings yet.</p> : (
                    <div className="bars">
                      {d.lead.map((l) => (
                        <div className="hbar" key={l.label}>
                          <span>{l.label}</span>
                          <div className="tr"><span style={{ width: `${(l.v / mxLead) * 100}%`, background: "var(--chart-a)" }} /></div>
                          <span className="v">{pct(l.v)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                  <h2 style={{ marginTop: 16 }}>Length of stay</h2>
                  {d.lead_n > 0 && (
                    <div className="bars">
                      {d.los.map((l) => (
                        <div className="hbar" key={l.label}>
                          <span>{l.label}</span>
                          <div className="tr"><span style={{ width: `${(l.v / mxLos) * 100}%`, background: "var(--chart-b)" }} /></div>
                          <span className="v">{pct(l.v)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </>
          );
        }}
      </Q>
    </>
  );
}

// ---------------------------------------------------------------------- channel mix
export function Channels() {
  const [days, setDays] = useState(90);
  const q = useHotelQuery<ChannelsData>(`channels?days=${days}`);
  const { hid } = useHotel();
  const nav = useNavigate();
  return (
    <>
      <PageHead
        title="Channel mix"
        sub={`Bookings made in the last ${days} days, by channel, and what each one really pays after commission and GST`}
        extra={
          <div className="seg" role="group" aria-label="Period">
            {[30, 90, 365].map((n) => <button key={n} aria-pressed={days === n} onClick={() => setDays(n)}>{n} days</button>)}
          </div>
        }
      />
      <Q q={q}>
        {(d) => {
          if (!d.rows.length) return <Empty title="No bookings in this period" text="Channel mix fills from STAAH bookings." action={["Open data sources", "settings?tab=sources"]} />;
          const mx = Math.max(...d.rows.map((c) => c.share), 0.01);
          return (
            <>
              <div className="grid kpis">
                <div className="panel kpi"><div className="label">Room revenue booked</div><div className="val">{lakh(d.gross)}</div><div className="cmp"><span>{d.rn} room nights</span></div></div>
                <div className="panel kpi"><div className="label">Commission + GST</div><div className="val">{d.cost_total == null ? "—" : lakh(d.cost_total)}</div>
                  <div className="cmp"><span>{d.cost_share == null ? "enter all commissions to see this" : `${pct(d.cost_share)} of room revenue`}{d.gst_total ? ` · GST ${lakh(d.gst_total)}` : ""}</span></div></div>
                <div className="panel kpi"><div className="label">Largest channel</div><div className="val">{d.rows[0].n}</div><div className="cmp"><span>{pct(d.rows[0].share)} of room nights</span></div></div>
              </div>
              {d.missing_commission.length > 0 && (
                <div className="panel">
                  <p className="note">Commission not entered for: <b>{d.missing_commission.join(", ")}</b>. STAAH bookings rarely carry commission, so enter each contract % once.</p>
                  <button className="btn small" onClick={() => nav(`/h/${hid}/settings?tab=channels`)}>Enter commissions</button>
                </div>
              )}
              <div className="panel">
                <div className="tbl-wrap">
                  <table>
                    <thead><tr><th>Channel</th><th>Bookings</th><th>Cancel rate</th><th>Room nights</th><th>Revenue</th><th>Gross ADR</th><th>Commission</th><th>GST on it</th><th>Total cost</th><th>Net ADR</th><th className="l">Share</th></tr></thead>
                    <tbody>
                      {d.rows.map((c) => (
                        <tr key={c.n}>
                          <td>{c.n}</td>
                          <td>{c.bookings}</td>
                          <td>{pctN(c.cancel_rate)}</td>
                          <td>{c.rn}</td>
                          <td>{lakh(c.revenue)}</td>
                          <td>{inrN(c.adr)}</td>
                          <td>{c.comm == null ? "—" : (c.comm * 100).toFixed(0) + "%"}</td>
                          <td>{c.gst == null ? "—" : (c.gst * 100).toFixed(1) + "%"}</td>
                          <td><b>{c.cost == null ? "—" : (c.cost * 100).toFixed(1) + "%"}</b></td>
                          <td><b>{inrN(c.net)}</b></td>
                          <td className="l" style={{ minWidth: 120 }}>
                            <div style={{ height: 10, background: "var(--soft)", borderRadius: 99, overflow: "hidden" }}>
                              <span style={{ display: "block", height: "100%", width: `${(c.share / mx) * 100}%`, background: "var(--chart-a)" }} />
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="note" style={{ marginTop: 8 }}>Revenue is room revenue from STAAH (day-wise rates where the booking detail was read, otherwise the booking total split evenly over its nights). OTAs add 18% GST on commission; hotels in the no-ITC slab cannot claim it back, so it is shown as a cost when ticked in channel settings.</p>
              </div>
            </>
          );
        }}
      </Q>
    </>
  );
}

// ------------------------------------------------------------ screens whose data source comes in a later phase
export const Leak = () => (
  <NotYet title="Money left on the table" sub="Night by night: where the hotel earned less than it could have" phase="phase 3 (forecast + rate shop history)"
    needs={["Compset rates captured every day for at least 4 weeks (rate shop, phase 2)", "Actual bookings and rates per night (STAAH sync: live)", "Demand forecast to value empty and underpriced nights (phase 3)"]} />
);
export const Compset = () => (
  <NotYet title="Compset & parity" sub="Where you sit against the hotels guests compare you with, and whether OTAs undercut your website" phase="phase 2 (rate shop on the server)"
    needs={["Competitor list per hotel (Hotel settings, from the existing urls YAML files)", "mmt_endpoint running on the server every morning for the next 90 nights", "Your own OTA prices from the same run for the parity check"]} />
);
export const Group = () => (
  <NotYet title="Group quote" sub="Displacement check: does this block earn more than the regular guests it pushes out?" phase="phase 3 (demand forecast)"
    needs={["Rooms on the books per night (STAAH sync: live)", "Expected pickup per night from the forecast (phase 3)", "Current rates per night (STAAH sync: live)"]} />
);
