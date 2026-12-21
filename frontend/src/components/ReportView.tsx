import { inr, lakh, pct, sgn } from "../lib/format";
import type { Block, Cell, ReportDoc } from "../lib/types";

function vp(a: number, b: number) {
  if (!b) return { t: "—", up: true };
  const d = a / b - 1;
  return { t: `${sgn(d)}${(d * 100).toFixed(1)}%`, up: d >= 0 };
}
function vpt(a: number, b: number) {
  const d = (a - b) * 100;
  return { t: `${sgn(d)}${d.toFixed(1)} pts`, up: d >= 0 };
}

/** Plain-text form of a cell, used for CSV export. */
export function cellText(c: Cell): string {
  if (c === null || c === undefined) return "";
  if (typeof c === "string" || typeof c === "number") return String(c);
  if ("inr" in c) return inr(c.inr);
  if ("lakh" in c) return lakh(c.lakh);
  if ("pct" in c) return pct(c.pct);
  if ("vp" in c) return vp(...c.vp).t;
  if ("vpt" in c) return vpt(...c.vpt).t;
  if ("delta" in c) return sgn(c.delta) + (c.fmt === "inr" ? inr(c.delta) : String(c.delta));
  if ("pill" in c) return c.pill;
  if ("text" in c) return c.note ? `${c.text} (${c.note})` : c.text;
  return "";
}

export function CellView({ c }: { c: Cell }) {
  if (c === null || c === undefined) return null;
  if (typeof c === "string" || typeof c === "number") return <>{c}</>;
  if ("vp" in c || "vpt" in c) {
    const r = "vp" in c ? vp(...c.vp) : vpt(...c.vpt);
    return <span className={r.up ? "up" : "down"}>{r.t}</span>;
  }
  if ("delta" in c) return <span className={c.delta >= 0 ? "up" : "down"}>{cellText(c)}</span>;
  if ("pill" in c) return <span className={`pill ${c.tone}`}>{c.pill}</span>;
  if ("text" in c)
    return (
      <>
        {c.text}
        {c.note && <div className="note">{c.note}</div>}
      </>
    );
  return <>{cellText(c)}</>;
}

function BlockView({ b }: { b: Block }) {
  switch (b.kind) {
    case "commentary":
      return <p className="commentary">{b.text}</p>;
    case "note":
      return <p className="note">{b.text}</p>;
    case "bullets":
      return (
        <ul className="note" style={{ margin: 0, paddingLeft: 16 }}>
          {b.items.map((t) => <li key={t}>{t}</li>)}
        </ul>
      );
    case "kv":
      return (
        <div className="kv">
          {b.items.map((it) => (
            <div key={it.label}>
              <b><CellView c={it.value} /></b>
              <span>{it.label}</span>
            </div>
          ))}
        </div>
      );
    case "table":
      return (
        <div className="tbl-wrap">
          <table>
            <thead><tr>{b.head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>
              {b.rows.map((r, i) => (
                <tr key={i} className={r.total ? "total" : ""}>
                  {r.cells.map((c, j) => <td key={j}><CellView c={c} /></td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
  }
}

export function ReportBody({ doc }: { doc: ReportDoc }) {
  return (
    <>
      {doc.sections.map((s) => {
        const tables = s.blocks.filter((b) => b.kind === "table");
        const sideBySide = tables.length === 2 && s.blocks.length === 2;
        return (
          <section key={s.title}>
            <h3>
              {s.title}
              {s.sub && <span className="sub">{s.sub}</span>}
            </h3>
            {sideBySide ? (
              <div className="grid half">{s.blocks.map((b, i) => <BlockView key={i} b={b} />)}</div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>{s.blocks.map((b, i) => <BlockView key={i} b={b} />)}</div>
            )}
          </section>
        );
      })}
    </>
  );
}

export function reportCsv(doc: ReportDoc): string {
  const esc = (s: string) => (/[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);
  const lines: string[] = [esc(doc.title), esc(doc.period), ""];
  for (const s of doc.sections) {
    lines.push(esc(s.title + (s.sub ? ` (${s.sub})` : "")));
    for (const b of s.blocks) {
      if (b.kind === "table") {
        lines.push(b.head.map(esc).join(","));
        b.rows.forEach((r) => lines.push(r.cells.map((c) => esc(cellText(c))).join(",")));
      } else if (b.kind === "kv") b.items.forEach((it) => lines.push(`${esc(it.label)},${esc(cellText(it.value))}`));
      else if (b.kind === "bullets") b.items.forEach((t) => lines.push(esc(t)));
      else lines.push(esc(b.text));
    }
    lines.push("");
  }
  return "﻿" + lines.join("\r\n");
}
