import { useState } from "react";
import { useAuth } from "../lib/auth";
import { api, useHotelAction, useHotelQuery } from "../lib/hotel";
import { ago } from "../lib/format";
import type { OtaChannel, ReputationData, Review } from "../lib/types";
import { PageHead, Pill, Q } from "../components/Ui";

function ReviewCard({ r, canReply }: { r: Review; canReply: boolean }) {
  const [draft, setDraft] = useState(r.reply);
  const approve = useHotelAction((hid, reply: string) => api.post(`/hotels/${hid}/reviews/${r.id}/approve`, { reply }));
  const status =
    r.status === "auto" ? <Pill tone="good">Auto-replied</Pill>
    : r.status === "posted" ? <Pill tone="good">Reply posted{r.posted_by ? ` by ${r.posted_by}` : ""}</Pill>
    : r.flag ? <Pill tone="bad">Manager · {r.flag}</Pill>
    : <Pill tone="warn">Awaiting approval</Pill>;
  const editable = r.status === "pending" && canReply;
  return (
    <div className="review">
      <div className="meta">
        <Pill>{r.src}</Pill>
        <span className="stars" aria-label={`${r.stars} of 5`}>{"★".repeat(r.stars)}{"☆".repeat(5 - r.stars)}</span>
        <span>{r.name} · {ago(r.received_at)}</span>
        {status}
      </div>
      <p>{r.text}</p>
      <div className="draft">
        <span className="lbl">{r.status === "pending" ? "AI draft reply" : "Reply"}</span>
        {editable ? <textarea aria-label={`Reply to ${r.name}`} value={draft} onChange={(e) => setDraft(e.target.value)} /> : r.reply}
      </div>
      {editable && (
        <div className="row">
          <button className="btn small primary" disabled={approve.isPending || !draft.trim()} onClick={() => approve.mutate(draft)}>Approve and post</button>
        </div>
      )}
    </div>
  );
}

export function Reputation() {
  const q = useHotelQuery<ReputationData>("reputation");
  const { user } = useAuth();
  return (
    <>
      <PageHead title="Reputation" sub="Reviews from MakeMyTrip, Google, Booking.com and Agoda, checked every 15 minutes" />
      <Q q={q}>
        {(d) => {
          const mx = Math.max(...d.themes.map((t) => t[1] + t[2]));
          return (
            <div className="grid two">
              <div className="panel">
                <h2>Review inbox <small>{d.pending} need approval</small></h2>
                <div className="list">{d.reviews.map((r) => <ReviewCard key={r.id} r={r} canReply={!!user?.can.reviews} />)}</div>
              </div>
              <div className="grid" style={{ alignContent: "start" }}>
                <div className="panel">
                  <h2>What guests talk about <small>last 90 days, mentions</small></h2>
                  <div className="bars">
                    {d.themes.map(([t, p, n]) => (
                      <div className="hbar" key={t}>
                        <span>{t}</span>
                        <div className="tr">
                          <span style={{ width: `${(p / mx) * 100}%`, background: "var(--good)" }} />
                          <span style={{ width: `${(n / mx) * 100}%`, background: "var(--bad)" }} />
                        </div>
                        <span className="v">{p}/{n}</span>
                      </div>
                    ))}
                  </div>
                  <div className="legend"><span><i style={{ background: "var(--good)" }} />positive</span><span><i style={{ background: "var(--bad)" }} />negative</span></div>
                  <p className="note" style={{ marginTop: 6 }}>{d.theme_note}</p>
                </div>
                <div className="panel">
                  <h2>Scores vs compset</h2>
                  <div className="tbl-wrap">
                    <table>
                      <thead><tr><th>Hotel</th><th>Google</th><th>MMT</th><th>Booking</th><th>Agoda</th><th>Reply rate</th><th>Reply time</th></tr></thead>
                      <tbody>
                        {d.scores.map((s) => (
                          <tr key={s.name} className={s.mine ? "mine" : ""}>
                            <td>{s.name}</td><td>{s.g}</td><td>{s.mmt}</td><td>{s.bk}</td><td>{s.ag}</td><td>{s.resp}</td><td>{s.rt}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="note">Booking.com and Agoda score out of 10, the others out of 5.</p>
                </div>
                <div className="panel">
                  <h2>Reply rules</h2>
                  <ul className="note" style={{ margin: 0, paddingLeft: 16 }}>
                    <li>4 to 5 stars with no complaint: reply posted automatically</li>
                    <li>1 to 3 stars: AI drafts, a manager approves</li>
                    <li>Refund, billing, cleanliness, safety, service failure or staff conduct: always a manager</li>
                  </ul>
                </div>
              </div>
            </div>
          );
        }}
      </Q>
    </>
  );
}

export function Content() {
  const q = useHotelQuery<OtaChannel[]>("ota");
  const { user } = useAuth();
  const toggle = useHotelAction((hid, v: { id: number; done: boolean }) => api.patch(`/hotels/${hid}/ota/${v.id}`, { done: v.done }));
  return (
    <>
      <PageHead title="OTA content" sub="Listing quality on each channel. Better listings rank higher on the OTA and turn more lookers into bookers." />
      <Q q={q}>
        {(chs) => (
          <div className="grid half">
            {chs.map((o) => {
              const done = o.items.filter((t) => t.done).length;
              return (
                <div className="panel" key={o.name}>
                  <h2>{o.name} <Pill tone={o.score >= 90 ? "good" : o.score >= 80 ? "warn" : "bad"}>{o.score}/100</Pill></h2>
                  <div className="hbar" style={{ gridTemplateColumns: "minmax(0,1fr) 70px", marginBottom: 8 }}>
                    <div className="tr"><span style={{ width: `${o.score}%`, background: "var(--chart-a)" }} /></div>
                    <span className="v note">{done}/{o.items.length} done</span>
                  </div>
                  {o.items.map((t) => (
                    <label className={`check${t.done ? " done" : ""}`} key={t.id}>
                      <input type="checkbox" checked={t.done} disabled={!user?.can.reviews} onChange={(e) => toggle.mutate({ id: t.id, done: e.target.checked })} />
                      <span>{t.label}</span>
                    </label>
                  ))}
                </div>
              );
            })}
          </div>
        )}
      </Q>
      <p className="note">The team does these by hand in each extranet. The tool finds what's missing and re-checks weekly.</p>
    </>
  );
}
