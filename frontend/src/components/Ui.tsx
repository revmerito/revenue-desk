import type { ReactNode } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import { useHotel } from "../lib/hotel";
import { fmtLong } from "../lib/format";

export function Topbar({ right }: { right?: ReactNode }) {
  return (
    <div className="topbar">
      <span className="demo">
        <b>Sample data</b> · connect your PMS and rate shop to see live numbers
      </span>
      <span>{right}</span>
    </div>
  );
}

export function PageHead({ title, sub, extra }: { title: string; sub: string; extra?: ReactNode }) {
  const { meta } = useHotel();
  return (
    <>
      <Topbar right={`${fmtLong(meta.business_date)} · prices for ${meta.roomtypes[0].name} room, 2 adults, room only`} />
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

export function Cmp({ a, b, f }: { a: number; b: number; f: (d: number) => string }) {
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

/** Renders loading / error states for a query and hands the data to children once it is there. */
export function Q<T>({ q, children }: { q: UseQueryResult<T>; children: (d: T) => ReactNode }) {
  if (q.isPending) return <div className="loading">Loading…</div>;
  if (q.isError) return <div className="error-box">{(q.error as Error).message}</div>;
  return <>{children(q.data as T)}</>;
}
