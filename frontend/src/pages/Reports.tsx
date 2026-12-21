import { useState } from "react";
import { useHotel, useHotelQuery } from "../lib/hotel";
import { useToast } from "../lib/toast";
import type { ReportDoc } from "../lib/types";
import { ReportBody, reportCsv } from "../components/ReportView";
import { PageHead, Q } from "../components/Ui";

export default function Reports() {
  const { meta } = useHotel();
  const toast = useToast();
  const list = useHotelQuery<{ id: string; title: string; sub: string }[]>("reports");
  const [rep, setRep] = useState("flash");
  const doc = useHotelQuery<ReportDoc>(`reports/${rep}`);

  const exportCsv = (d: ReportDoc) => {
    const url = URL.createObjectURL(new Blob([reportCsv(d)], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${meta.name} - ${d.title} - ${d.period}.csv`.replace(/[\\/:*?"<>|]/g, "-");
    a.click();
    URL.revokeObjectURL(url);
    toast("CSV downloaded");
  };

  return (
    <>
      <PageHead title="Reports" sub="Every report an owner, GM or revenue manager asks for, generated from the same data" />
      <div className="rep-layout">
        <nav className="rep-list" aria-label="Reports">
          {(list.data ?? []).map((r) => (
            <button key={r.id} aria-current={r.id === rep} onClick={() => setRep(r.id)}>
              <b>{r.title}</b>
              <small>{r.sub}</small>
            </button>
          ))}
        </nav>
        <Q q={doc}>
          {(d) => (
            <article className="doc">
              <div className="doc-head">
                <div>
                  <h2>{d.title}</h2>
                  <p>{meta.name}, {meta.city}{d.period ? ` · ${d.period}` : ""} · generated {d.generated}</p>
                </div>
                {d.id !== "schedule" && (
                  <div className="row">
                    <button className="btn small" onClick={() => exportCsv(d)}>Export CSV</button>
                    <button className="btn small" onClick={() => window.print()}>Print / PDF</button>
                  </div>
                )}
              </div>
              <div className="doc-body">
                <ReportBody doc={d} />
              </div>
            </article>
          )}
        </Q>
      </div>
    </>
  );
}
