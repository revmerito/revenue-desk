import type { ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import type { UseQueryResult } from "@tanstack/react-query";
import { useHotel } from "../lib/hotel";
import { ago, fmtLong } from "../lib/format";
import type { Freshness } from "../lib/types";

/** Where the numbers come from and how fresh they are. Replaces the old "sample data" banner. */
export function FreshChip({ f }: { f: Freshness }) {
  if (!f.connected) return <span className="fresh warn"><b>STAAH not connected</b> · no live data yet</span>;
  if (f.status === "expired") return <span className="fresh bad"><b>STAAH session expired</b> · reconnect on Data sources</span>;
  if (f.status === "error") return <span className="fresh bad"><b>STAAH sync error</b> · see Data sources</span>;
  if (!f.bookings_at && !f.ari_at) return <span className="fresh warn"><b>STAAH connected</b> · first sync not run yet</span>;
  const last = [f.bookings_at, f.ari_at].filter(Boolean).sort()[0] as string;
  const stale = Date.now() - new Date(last).getTime() > 3 * 3600_000;
  return (
    <span className={`fresh ${stale ? "warn" : "ok"}`}>
      <b>STAAH{f.mode === "web" ? " (test session)" : ""}</b> · bookings {f.bookings_at ? ago(f.bookings_at) : "—"} · rates {f.ari_at ? ago(f.ari_at) : "—"}
    </span>
  );
}

export function Topbar({ left, right }: { left?: ReactNode; right?: ReactNode }) {
  return (
    <div className="topbar">
      <span>{left}</span>
      <span>{right}</span>
    </div>
  );
}

export function PageHead({ title, sub, extra }: { title: string; sub: string; extra?: ReactNode }) {
  const { meta } = useHotel();
  return (
    <>
      <Topbar left={<FreshChip f={meta.freshness} />} right={`${fmtLong(meta.today)} · ${meta.timezone}`} />
      <div className="head">
        <div>
          <h1>{title}</h1>
          <p>{sub}</p>
        </div>
        <div className="row">{extra}</div>
      </div>
    </>
  );
}

export function Cmp({ a, b, f }: { a: number | null | undefined; b: number | null | undefined; f: (d: number) => string }) {
  if (a == null || b == null) return <span className="note">—</span>;
  const d = a - b;
  return (
    <span className={d >= 0 ? "up" : "down"}>
      {d > 0 ? "+" : ""}
      {f(d)}
    </span>
  );
}

export function Pill({ tone = "n", children }: { tone?: string; children: ReactNode }) {
  return <span className={`pill ${tone}`}>{children}</span>;
}

/** An honest empty state: what is missing and how to get it. */
export function Empty({ title, text, steps, action }: { title: string; text?: string; steps?: string[]; action?: [string, string] }) {
  const { hid } = useHotel();
  const nav = useNavigate();
  return (
    <div className="empty">
      <h2>{title}</h2>
      {text && <p>{text}</p>}
      {steps && steps.length > 0 && <ul>{steps.map((s) => <li key={s}>{s}</li>)}</ul>}
      {action && (
        <div className="row">
          <button className="btn primary" onClick={() => nav(`/h/${hid}/${action[1]}`)}>{action[0]}</button>
        </div>
      )}
    </div>
  );
}

/** A screen whose data source is not built yet. Says which phase brings it, instead of showing invented numbers. */
export function NotYet({ title, sub, needs, phase }: { title: string; sub: string; needs: string[]; phase: string }) {
  return (
    <>
      <PageHead title={title} sub={sub} />
      <Empty title="Not live yet" text={`This screen turns on in ${phase}. It will only show real numbers, so until its data arrives it stays empty.`} steps={needs} />
    </>
  );
}

/** Renders loading / error states for a query and hands the data to children once it is there. */
export function Q<T>({ q, children }: { q: UseQueryResult<T>; children: (d: T) => ReactNode }) {
  if (q.isPending) return <div className="loading">Loading…</div>;
  if (q.isError) return <div className="error-box">{(q.error as Error).message}</div>;
  return <>{children(q.data as T)}</>;
}
