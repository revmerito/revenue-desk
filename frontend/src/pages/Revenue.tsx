import { useEffect, useState } from "react";
import { api, useHotel, useHotelAction, useHotelQuery } from "../lib/hotel";
import { inr, lakh, pct, sgn } from "../lib/format";
import type { ChannelsData, CompsetData, GroupData, GroupInput, LeakData, PaceData } from "../lib/types";
import { BarChart, Legend, LineChart } from "../components/Charts";
import { PageHead, Pill, Q } from "../components/Ui";

// ------------------------------------------------------------ money left on the table
export function Leak() {
  const { meta } = useHotel();
  const q = useHotelQuery<LeakData>("leak");
  return (
    <>
      <PageHead title="Money left on the table" sub={`Last 90 days, night by night: where ${meta.name} earned less than it could have`} />
      <Q q={q}>
        {(L) => {
          const mx = Math.max(...L.parts.map((p) => p[1]), 1);
          return (
            <>
              <div className="panel loss-hero">
                <div>
                  <div className="label">{L.period} · {L.nights} nights</div>
                  <div className="big">{lakh(L.total)}</div>
                  <p>left on the table, on top of the {lakh(L.revenue)} room revenue the hotel earned. That is {pct(L.total / L.revenue)} more revenue for the same rooms.</p>
                </div>
                <div className="loss-split">
                  {L.parts.map(([t, v]) => (
                    <div key={t}><span>{t}</span><b>{lakh(v)}</b><i style={{ width: `${Math.max(1, (v / mx) * 100)}%` }} /></div>
                  ))}
                </div>
              </div>
              <div className="grid kpis">
                {L.cards.map((c) => (
                  <div className="panel leakcard" key={c.title}><div className="amt">{lakh(c.amt)}</div><b>{c.title}</b><p>{c.text}</p></div>
                ))}
              </div>
              <div className="grid">
                <div className="panel">
                  <h2>Worst nights <small>biggest single-night losses</small></h2>
                  <div className="tbl-wrap">
                    <table>
                      <thead><tr><th>Night</th><th className="l">What happened</th><th>Your rate</th><th>Right rate</th><th>Lost</th></tr></thead>
                      <tbody>
                        {L.worst.map((x) => (
                          <tr key={x.label}>
                            <td><b>{x.label}</b>{x.event && <div className="note">{x.event}</div>}</td>
                            <td className="l" style={{ whiteSpace: "normal", minWidth: 260 }}>
                              <Pill tone={x.type === "cheap" ? "warn" : "bad"}>{x.type === "cheap" ? "Sold too cheap" : "Priced too high"}</Pill> <span className="note">{x.story}</span>
                            </td>
                            <td>{inr(x.rate)}</td>
                            <td>{inr(x.opt)}</td>
                            <td className="down"><b>{inr(x.loss)}</b></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
                <div className="grid half">
                  <div className="panel chart">
                    <h2>Lost revenue by month</h2>
                    <BarChart labels={L.by_month.labels} groups={[L.by_month.cheap, L.by_month.high]} colors={["var(--warn)", "var(--bad)"]} yFmt={(v) => "₹" + (v / 1e5).toFixed(1) + "L"} h={200} />
                    <Legend items={[["var(--warn)", "Sold too cheap"], ["var(--bad)", "Priced too high"]]} />
                  </div>
                  <div className="panel">
                    <h2>How each leak gets closed</h2>
                    <ul className="note" style={{ margin: 0, paddingLeft: 16, display: "flex", flexDirection: "column", gap: 4 }}>
                      <li><b>Sold too cheap:</b> pickup running ahead of last year raises the rate before the hotel fills.</li>
                      <li><b>Priced too high:</b> when pickup stalls and the compset is cheaper, the rate drops early, not on the day.</li>
                      <li><b>OTA cheaper:</b> the parity check runs every morning and names the extranet setting to fix.</li>
                      <li><b>Groups:</b> every quote goes through the displacement check first.</li>
                    </ul>
                  </div>
                </div>
              </div>
              <p className="note">Method: the right rate for each night uses the same formula as the rate calendar (compset median × review position × demand), capped by the owner's floor and ceiling. Rooms lost or gained use a simple price-response estimate. All figures are estimates.</p>
            </>
          );
        }}
      </Q>
    </>
  );
}

// --------------------------------------------------------------------- pace & pickup
export function Pace() {
  const { meta } = useHotel();
  const q = useHotelQuery<PaceData>("pace");
  return (
    <>
      <PageHead title="Pace & pickup" sub="Are we ahead or behind, and how fast is business coming in" />
      <Q q={q}>
        {(d) => {
          const mxLead = Math.max(...d.lead.map((l) => l.v));
          return (
            <>
              <div className="panel">
                <h2>Monthly pace <small>room nights · on books today vs same time last year vs budget</small></h2>
                <div className="tbl-wrap">
                  <table>
                    <thead><tr><th>Month</th><th>On books</th><th>STLY</th><th>Pace</th><th>Forecast</th><th>Budget</th><th>Fcst vs budget</th><th>Revenue forecast</th></tr></thead>
                    <tbody>
                      {d.months.map((a) => (
                        <tr key={a.label}>
                          <td>{a.label}{a.shown < a.n_days && <span className="note"> (to {a.last_day}th)</span>}</td>
                          <td>{a.otb}</td>
                          <td>{a.stly}</td>
                          <td><Pill tone={a.pace >= 0 ? "good" : "bad"}>{sgn(a.pace)}{Math.round(a.pace * 100)}%</Pill></td>
                          <td>{a.fc}</td>
                          <td>{a.bud_rn}</td>
                          <td className={a.fc_vs_bud >= 0 ? "up" : "down"}>{sgn(a.fc_vs_bud)}{a.fc_vs_bud}</td>
                          <td>{lakh(a.fc_rev)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="note">STLY = rooms that were on the books for the same nights, on the same day last year.</p>
              </div>
              <div className="panel chart">
                <h2>On books vs STLY <small>next 60 nights · dashed lines mark events</small></h2>
                <LineChart
                  labels={d.chart.labels}
                  series={[{ data: d.chart.fc, color: "var(--chart-c)", dash: true }, { data: d.chart.stly, color: "var(--chart-a)" }, { data: d.chart.otb, color: "var(--chart-b)", area: true }]}
                  markers={d.chart.markers}
                  yMin={0}
                  yMax={meta.rooms}
                  yFmt={(v) => String(Math.round(v))}
                />
                <Legend items={[["var(--chart-b)", "On books today"], ["var(--chart-a)", "Same time last year"], ["var(--chart-c)", "Forecast"]]} />
              </div>
              <div className="grid half">
                <div className="panel chart">
                  <h2>Daily pickup <small>new room nights booked per day, cancellations below</small></h2>
                  <BarChart labels={d.pickup.map((x) => x.l)} groups={[d.pickup.map((x) => x.b), d.pickup.map((x) => x.c)]} colors={["var(--chart-a)", "var(--bad)"]} yFmt={(v) => String(Math.round(v))} neg />
                </div>
                <div className="panel">
                  <h2>Booking window <small>last 90 days</small></h2>
                  <div className="bars">
                    {d.lead.map((l) => (
                      <div className="hbar" key={l.label}>
                        <span>{l.label}</span>
                        <div className="tr"><span style={{ width: `${(l.v / mxLead) * 100}%`, background: "var(--chart-a)" }} /></div>
                        <span className="v">{pct(l.v)}</span>
                      </div>
                    ))}
                  </div>
                  <p className="note" style={{ marginTop: 10 }}>{d.lead_note}</p>
                </div>
              </div>
            </>
          );
        }}
      </Q>
    </>
  );
}

// ------------------------------------------------------------------ compset & parity
export function Compset() {
  const q = useHotelQuery<CompsetData>("compset");
  return (
    <>
      <PageHead title="Compset & parity" sub="Where you sit against the 5 hotels guests compare you with, and whether OTAs undercut your website" />
      <Q q={q}>
        {(d) => {
          const D = d.days;
          const lo = Math.floor(Math.min(...D.map((x) => Math.min(x.min, x.rate, x.rec))) / 1000) * 1000;
          const hi = Math.ceil(Math.max(...D.map((x) => Math.max(x.max, x.rate, x.rec))) / 1000) * 1000;
          return (
            <>
              <div className="panel chart">
                <h2>Market position <small>next 14 nights</small></h2>
                <LineChart
                  labels={D.map((x) => x.short)}
                  band={{ lo: D.map((x) => x.min), hi: D.map((x) => x.max) }}
                  series={[{ data: D.map((x) => x.median), color: "var(--chart-a)" }, { data: D.map((x) => x.rate), color: "var(--chart-b)" }, { data: D.map((x) => x.rec), color: "var(--good)", dash: true }]}
                  markers={D.map((x, i) => (x.has_event ? i : -1)).filter((i) => i >= 0)}
                  yMin={lo}
                  yMax={hi}
                  yFmt={(v) => "₹" + (v / 1000).toFixed(0) + "k"}
                />
                <Legend items={[["var(--chart-b)", "Your rate"], ["var(--good)", "Recommended"], ["var(--chart-a)", "Compset median"], ["var(--chart-band)", "Compset low to high"]]} />
              </div>
              <div className="panel">
                <h2>Rate shop <small>lowest public rate, shopped 06:00 today</small></h2>
                <div className="tbl-wrap">
                  <table>
                    <thead><tr><th>Hotel</th><th>Score</th>{D.map((x) => <th key={x.k}>{x.label}</th>)}</tr></thead>
                    <tbody>
                      <tr><td className="note">Demand</td><td />{D.map((x) => <td key={x.k} className="note">{x.demand_note}</td>)}</tr>
                      <tr className="mine"><td>You</td><td>{d.my_score}</td>{D.map((x) => <td key={x.k}>{inr(x.rate)}</td>)}</tr>
                      {d.hotels.map((h, j) => (
                        <tr key={h.name}><td>{h.name}</td><td>{h.score}</td>{D.map((x) => <td key={x.k}>{inr(x.comp[j])}</td>)}</tr>
                      ))}
                      <tr className="total"><td>Median</td><td />{D.map((x) => <td key={x.k}>{inr(x.median)}</td>)}</tr>
                      <tr><td>Your rank</td><td />{D.map((x) => <td key={x.k}><Pill tone={x.rank <= 2 ? "good" : x.rank >= 5 ? "bad" : "n"}>{x.rank} of 6</Pill></td>)}</tr>
                    </tbody>
                  </table>
                </div>
                <p className="note">{d.rank_note}</p>
              </div>
              <div className="panel">
                <h2>Rate parity <small>your {d.roomtype} room as a guest sees it on each channel</small></h2>
                <div className="tbl-wrap">
                  <table>
                    <thead><tr><th>Channel</th>{D.map((x) => <th key={x.k}>{x.label}</th>)}</tr></thead>
                    <tbody>
                      {d.channels.map((c) => (
                        <tr key={c}>
                          <td>{c}</td>
                          {D.map((x) => {
                            const v = x.parity[c], bad = c !== "Direct" && v < x.parity.Direct;
                            return <td key={x.k}>{bad ? <Pill tone="bad">{inr(v)}</Pill> : inr(v)}</td>;
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="note">Likely causes: an Agoda member discount set in its extranet, and an MMT promotion that was never switched off. Fix in each extranet; this check runs every morning.</p>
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
  const q = useHotelQuery<ChannelsData>("channels");
  return (
    <>
      <PageHead title="Channel mix" sub="Where bookings come from and what each one really pays after commission and GST · last 30 days" />
      <Q q={q}>
        {(d) => {
          const mx = Math.max(...d.rows.map((c) => c.share));
          return (
            <>
              <div className="grid kpis">
                <div className="panel kpi"><div className="label">Commission + GST · 30 days</div><div className="val">{lakh(d.cost_total)}</div>
                  <div className="cmp"><span>{pct(d.cost_share)} of room revenue{d.gst_total > 0 ? ` · GST alone ${lakh(d.gst_total)}` : ""}</span></div></div>
                <div className="panel kpi"><div className="label">Zero or low-fee share</div><div className="val">{pct(d.low_share)}</div><div className="cmp"><span>{d.low_names}</span></div></div>
                <div className="panel kpi"><div className="label">Move 5% from {d.ota_name} to direct</div><div className="val up">+{inr(d.save)}</div><div className="cmp"><span>per month, same rooms sold</span></div></div>
              </div>
              <div className="panel">
                <div className="tbl-wrap">
                  <table>
                    <thead><tr><th>Channel</th><th className="l">Terms</th><th>Share</th><th>Room nights</th><th>Gross ADR</th><th>Commission</th><th>GST on it</th><th>Total cost</th><th>Net ADR</th><th className="l">Share</th></tr></thead>
                    <tbody>
                      {d.rows.map((c) => (
                        <tr key={c.n}>
                          <td>{c.n}</td>
                          <td className="l note">{c.t}</td>
                          <td>{pct(c.share)}</td>
                          <td>{c.rn}</td>
                          <td>{inr(c.adr)}</td>
                          <td>{c.comm ? (c.comm * 100).toFixed(0) + "%" : "—"}</td>
                          <td>{c.gst ? (c.gst * 100).toFixed(1) + "%" : c.claimable ? <span className="note">claimable</span> : "—"}</td>
                          <td><b>{c.cost ? (c.cost * 100).toFixed(1) + "%" : "0%"}</b></td>
                          <td><b>{inr(c.net)}</b></td>
                          <td className="l" style={{ minWidth: 120 }}>
                            <div style={{ height: 10, background: "var(--soft)", borderRadius: 99, overflow: "hidden" }}>
                              <span style={{ display: "block", height: "100%", width: `${(c.share / mx) * 100}%`, background: c.low_fee ? "var(--good)" : "var(--chart-a)" }} />
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="note" style={{ marginTop: 8 }}>OTAs charge commission on the room rate and add 18% GST on that commission. Since 22 Sep 2025, rooms up to ₹7,500 a night carry 5% GST without input tax credit, so that 18% is a straight cost. Above ₹7,500 the room carries 18% GST with input credit, so the hotel can claim it back. Rates shown are typical for independent hotels in India; your own contracts may differ.</p>
                <p className="note">A direct booking nets about {inr(d.direct_gain)} more per night than {d.ota_name}. Google Hotels free booking links and a "best price on our website" message move this number.</p>
              </div>
            </>
          );
        }}
      </Q>
    </>
  );
}

// ---------------------------------------------------------------------- group quote
export function Group() {
  const q = useHotelQuery<GroupData>("group");
  return (
    <>
      <PageHead title="Group quote" sub="Displacement check: does this block earn more than the regular guests it pushes out?" />
      <Q q={q}>{(d) => <GroupBody d={d} />}</Q>
    </>
  );
}

function GroupBody({ d }: { d: GroupData }) {
  const [f, setF] = useState<GroupInput>(d.input);
  useEffect(() => setF(d.input), [d.input]);
  const save = useHotelAction((hid, g: GroupInput) => api.put(`/hotels/${hid}/group`, g));
  const update = (patch: Partial<GroupInput>) => {
    const n = { ...f, ...patch };
    setF(n);
    if (n.name && n.nights >= 1 && n.nights <= 5 && n.rooms >= 1) save.mutate(n);
  };
  const num = (k: keyof GroupInput) => (e: React.ChangeEvent<HTMLInputElement>) => update({ [k]: Math.max(0, Number(e.target.value) || 0) } as Partial<GroupInput>);
  const v = d.verdict;
  return (
    <div className="grid two">
      <div className="panel">
        <h2>Enquiry</h2>
        <div className="form">
          <label className="field">Group name<input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} onBlur={() => update({})} /></label>
          <label className="field">
            Arrival
            <select value={f.arr} onChange={(e) => update({ arr: e.target.value })}>
              {d.options.map((o) => <option key={o.k} value={o.k}>{o.label}</option>)}
            </select>
          </label>
          <label className="field">Nights<input type="number" min={1} max={5} value={f.nights} onChange={num("nights")} /></label>
          <label className="field">Rooms per night<input type="number" min={1} max={d.cap} value={f.rooms} onChange={num("rooms")} /></label>
          <label className="field">Group rate per room (₹)<input type="number" step={100} min={1000} value={f.rate} onChange={num("rate")} /></label>
          <label className="field">Food & banquet per room night (₹)<input type="number" step={100} min={0} value={f.fnb} onChange={num("fnb")} /></label>
        </div>
        <div className="tbl-wrap" style={{ marginTop: 14 }}>
          <table>
            <thead><tr><th>Night</th><th>Regular demand</th><th>Rooms left for them</th><th>Guests displaced</th><th>Their rate</th><th>Lost revenue</th><th>Group rooms</th></tr></thead>
            <tbody>
              {d.nights.map((n) => (
                <tr key={n.label}>
                  <td>{n.label}</td><td>{n.fc}</td><td>{n.avail}</td><td className={n.disp ? "down" : ""}>{n.disp}</td>
                  <td>{inr(n.rate)}</td><td>{inr(n.disp_rev)}</td><td>{inr(n.grp_rev)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="grid" style={{ alignContent: "start" }}>
        <div className={`verdict ${v.tone}`}><span className="note">Recommendation</span><h3>{v.title}</h3><p>{v.text}</p></div>
        <div className="calc">
          <div className="ln"><span>Group room revenue</span><span>{inr(d.t_group)}</span></div>
          <div className="ln"><span>Food & banquet profit (35% margin)</span><span>+{inr(d.fnb_profit)}</span></div>
          <div className="ln"><span>Regular guests turned away</span><span className="down">−{inr(d.t_disp)}</span></div>
          <div className="ln tot"><span>Net gain</span><span className={d.net >= 0 ? "up" : "down"}>{inr(d.net)}</span></div>
          <div className="ln"><span>Break-even group rate</span><span>{inr(d.min_rate)}</span></div>
        </div>
        <p className="note">Regular demand comes from the forecast. Displaced guests are valued at the higher of current and recommended BAR. The quote is saved for everyone on this hotel.</p>
      </div>
    </div>
  );
}
