import { useEffect, useRef } from "react";
import { useHotelQuery } from "../lib/hotel";
import { ago, inrN, pctN, sgn } from "../lib/format";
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

const STATUS: Record<string, string> = { confirmed: "good", modified: "n", cancelled: "bad", pending: "warn", no_show: "bad" };

function Body({ d }: { d: DayDetail }) {
  const x = d.day;
  const live = d.bookings.filter((b) => b.status === "confirmed" || b.status === "modified");
  return (
    <>
      <div>
        <h2 style={{ fontSize: 20 }}>
          {x.label} {d.year}
        </h2>
        <p className="note">
          {x.events.length ? x.events.join(", ") + " · " : ""}
          {x.ari_synced_at ? `rates read from STAAH ${ago(x.ari_synced_at)}` : "no rates synced for this night"}
        </p>
      </div>
      <div className="mini">
        <div><b>{x.otb}{d.cap ? `/${d.cap}` : ""}</b><span>On books</span></div>
        <div><b>{pctN(x.occ)}</b><span>Occupancy</span></div>
        <div><b>{inrN(x.adr)}</b><span>ADR on books</span></div>
        <div><b>{sgn(x.p1)}{x.p1} / {sgn(x.p7)}{x.p7}</b><span>Pickup 1 / 7 days</span></div>
        <div><b>{x.stly ?? "—"}</b><span>Same time last year</span></div>
        <div><b>{x.avail ?? "—"}</b><span>Rooms left (STAAH)</span></div>
      </div>

      <div>
        <h3>Loaded in STAAH</h3>
        {d.roomtypes.length === 0 ? <p className="note">No rates synced for this night yet.</p> : (
          <div className="tbl-wrap">
            <table>
              <thead><tr><th>Room / plan</th><th>Rate</th><th>Left</th><th>Sold</th><th className="l">Restrictions</th></tr></thead>
              <tbody>
                {d.roomtypes.map((r, i) => (
                  <tr key={i}>
                    <td>{r.room}{r.plan ? <span className="note"> · plan {r.plan}</span> : null}</td>
                    <td>{inrN(r.rate)}</td>
                    <td>{r.avail ?? "—"}{r.total ? `/${r.total}` : ""}</td>
                    <td>{r.sold ?? ""}</td>
                    <td className="l">
                      {r.stop_sell && <Pill tone="bad">Stop sell</Pill>} {r.cta && <Pill>CTA</Pill>} {r.ctd && <Pill>CTD</Pill>}{" "}
                      {r.min_stay && r.min_stay > 1 ? <Pill>Min {r.min_stay}</Pill> : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="note">Revenue Desk reads these from STAAH and never changes them. Change rates in STAAH; the next sync shows them here.</p>
      </div>

      <div>
        <h3>Bookings for this night <small className="note">{live.length} live</small></h3>
        {d.bookings.length === 0 ? <p className="note">No bookings for this night yet.</p> : (
          <div className="tbl-wrap">
            <table>
              <thead><tr><th>Channel</th><th>Booked</th><th>Lead</th><th>Nights</th><th>Rooms</th><th>Rate / night</th><th>Status</th></tr></thead>
              <tbody>
                {d.bookings.map((b, i) => (
                  <tr key={i}>
                    <td>{b.channel}{b.room ? <div className="note">{b.room}</div> : null}</td>
                    <td>{ago(b.booked)}</td>
                    <td>{b.lead}d</td>
                    <td>{b.nights}</td>
                    <td>{b.rooms}</td>
                    <td>{inrN(b.rate)}</td>
                    <td><Pill tone={STATUS[b.status] ?? "n"}>{b.status.replace("_", "-")}</Pill></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="note">Guest names, phones and emails are not stored in Revenue Desk.</p>
      </div>
      {(d.floor || d.ceiling) && <p className="note">Price limits: floor {inrN(d.floor)}, ceiling {inrN(d.ceiling)}.</p>}
    </>
  );
}
