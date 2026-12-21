import { useEffect, useRef, useState } from "react";
import { useAuth } from "../lib/auth";
import { api, useHotel, useHotelAction, useHotelQuery } from "../lib/hotel";
import { inr, pct, sgn } from "../lib/format";
import type { DayDetail } from "../lib/types";
import { Pill, Q } from "./Ui";

export default function DayDrawer({ k, onClose }: { k: string; onClose: () => void }) {
  const q = useHotelQuery<DayDetail>(`days/${k}`);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => closeRef.current?.focus(), []);
  return (
    <>
      <div className="scrim" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label="Night detail">
        <button className="x" ref={closeRef} onClick={onClose}>
          Close
        </button>
        <Q q={q}>{(d) => <Body d={d} />}</Q>
      </aside>
    </>
  );
}

function Body({ d }: { d: DayDetail }) {
  const { meta } = useHotel();
  const { user } = useAuth();
  const x = d.day, c = d.calc;
  const [rate, setRate] = useState(String(x.rec));
  useEffect(() => setRate(String(x.rec)), [x.rec]);
  const apply = useHotelAction((hid, v: number) => api.post(`/hotels/${hid}/days/${x.k}/rate`, { rate: v }));
  const restr = useHotelAction((hid) => api.post(`/hotels/${hid}/days/${x.k}/restriction`));
  const canPrice = !!user?.can.price;
  const g = x.gap;
  return (
    <>
      <div>
        <h2 style={{ fontSize: 20 }}>
          {x.label} {d.year}
        </h2>
        <p className="note">
          {meta.name} · {d.context} · {x.i === 0 ? "tonight" : `${x.i} days out`}
        </p>
      </div>
      <div className="mini">
        <div>
          <b>
            {x.otb}/{meta.rooms}
          </b>
          <span>On books ({pct(x.otb / meta.rooms)})</span>
        </div>
        <div>
          <b>{pct(x.demand)}</b>
          <span>Forecast · {x.fc} rooms</span>
        </div>
        <div>
          <b>{x.stly}</b>
          <span>STLY on books</span>
        </div>
        <div>
          <b>
            +{x.p1} / +{x.p7}
          </b>
          <span>Pickup 1 / 7 days</span>
        </div>
      </div>
      <div className="panel" style={{ padding: 12 }}>
        <h2 style={{ fontSize: 14 }}>Rate decision</h2>
        <div className="calc">
          <div className="ln"><span>Compset median</span><span>{inr(c.median)}</span></div>
          <div className="ln"><span>Your position (review score {c.score_rank_label} of 6)</span><span>× {c.pos_adj.toFixed(2)}</span></div>
          <div className="ln"><span>Demand (forecast {pct(x.demand)})</span><span>× {c.df.toFixed(2)}</span></div>
          <div className="ln">
            <span>Pace vs last year ({sgn(c.pace - 1)}{Math.round((c.pace - 1) * 100)}%)</span>
            <span>× {c.pace_adj.toFixed(2)}</span>
          </div>
          <div className="ln"><span className="note">Floor {inr(c.floor)} · ceiling {inr(c.ceil)}, set by owner</span><span /></div>
          <div className="ln tot"><span>Recommended BAR</span><span>{inr(x.rec)}</span></div>
          <div className="ln">
            <span>Current BAR</span>
            <span>
              {inr(x.rate)}{" "}
              {x.applied ? <Pill tone="good">applied</Pill> : <Pill tone={g > 0 ? "good" : g < 0 ? "bad" : "n"}>{sgn(g)}{Math.round(g * 100)}%</Pill>}
            </span>
          </div>
          {x.flagged && (
            <div className="ln">
              <span>Estimated effect on {c.remaining} rooms still to sell</span>
              <span className="up">+{inr(x.impact)}</span>
            </div>
          )}
        </div>
        {canPrice ? (
          <div className="form" style={{ marginTop: 10 }}>
            <label className="field">
              Set BAR ({meta.roomtypes[0].name})
              <input type="number" step={100} min={c.floor} max={c.ceil} value={rate} onChange={(e) => setRate(e.target.value)} />
            </label>
            <div className="field" style={{ justifyContent: "flex-end" }}>
              <button className="btn primary" disabled={apply.isPending} onClick={() => apply.mutate(Number(rate))}>
                Apply to all channels
              </button>
            </div>
          </div>
        ) : (
          <p className="note" style={{ marginTop: 10 }}>Your role can view prices but not change them.</p>
        )}
        {x.restr && (
          <>
            <div className="row" style={{ marginTop: 10 }}>
              <Pill tone="warn">Suggested</Pill>
              <span>{x.restr}</span>
              {canPrice && (
                <button className="btn small" disabled={x.restr_applied || restr.isPending} onClick={() => restr.mutate(undefined)}>
                  {x.restr_applied ? "Set" : "Set restriction"}
                </button>
              )}
            </div>
            <p className="note">Stops one-night bookings from blocking a peak night you can sell as part of a longer stay.</p>
          </>
        )}
      </div>
      <div className="panel" style={{ padding: 12 }}>
        <h2 style={{ fontSize: 14 }}>Room types</h2>
        <div className="tbl-wrap">
          <table>
            <thead><tr><th>Room</th><th>Rooms</th><th>On books</th><th>Left</th><th>BAR</th></tr></thead>
            <tbody>
              {d.roomtypes.map((r) => (
                <tr key={r.name}><td>{r.name}</td><td>{r.cap}</td><td>{r.otb}</td><td>{r.left}</td><td>{inr(r.bar)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">Higher room types follow {meta.roomtypes[0].name} with a fixed difference. {d.upgrade_note}</p>
      </div>
      <div className="panel" style={{ padding: 12 }}>
        <h2 style={{ fontSize: 14 }}>Compset this night <small>lowest public rate</small></h2>
        <div className="tbl-wrap">
          <table>
            <thead><tr><th>Hotel</th><th>Google score</th><th>Rate</th></tr></thead>
            <tbody>
              {d.compset.map((h) => (
                <tr key={h.name} className={h.me ? "mine" : ""}><td>{h.name}</td><td>{h.score}</td><td>{inr(h.rate)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      {d.parity && (
        <div className="panel" style={{ padding: 12 }}>
          <h2 style={{ fontSize: 14 }}>Your rate by channel</h2>
          <div className="tbl-wrap">
            <table>
              <thead><tr><th>Channel</th><th>Rate shown</th><th></th></tr></thead>
              <tbody>
                {d.parity.map((p) => (
                  <tr key={p.channel}>
                    <td>{p.channel}</td>
                    <td>{inr(p.rate)}</td>
                    <td>{p.below ? <Pill tone="bad">below direct</Pill> : <Pill>ok</Pill>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </>
  );
}
