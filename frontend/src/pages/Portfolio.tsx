import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { fmtLong, lakh, pct } from "../lib/format";
import type { Hotel, PortfolioData } from "../lib/types";
import { Pill, Q, Topbar } from "../components/Ui";

export default function Portfolio() {
  const q = useQuery({ queryKey: ["portfolio"], queryFn: () => api.get<PortfolioData>("/portfolio") });
  const { user } = useAuth();
  const nav = useNavigate();
  return (
    <Q q={q}>
      {(d) => {
        const rows = d.rows;
        const sum = (f: (s: PortfolioData["rows"][number]["summary"]) => number) => rows.reduce((a, r) => a + f(r.summary), 0);
        return (
          <>
            <Topbar right={fmtLong(d.business_date)} />
            <div className="head">
              <div>
                <h1>All hotels</h1>
                <p>Every property you manage, and where the money is waiting today</p>
              </div>
            </div>
            <div className="grid kpis">
              <div className="panel kpi"><div className="label">Properties</div><div className="val">{rows.length}</div><div className="cmp"><span>{sum((s) => s.cap)} rooms in total</span></div></div>
              <div className="panel kpi"><div className="label">Price alerts · next 30 days</div><div className="val">{sum((s) => s.alerts)}</div><div className="cmp"><span>across all hotels</span></div></div>
              <div className="panel kpi"><div className="label">Estimated upside</div><div className="val up">+{lakh(sum((s) => s.upside))}</div><div className="cmp"><span>if underpriced dates are fixed</span></div></div>
              <div className="panel kpi"><div className="label">Left on the table · 90 days</div><div className="val down">{lakh(sum((s) => s.leak))}</div><div className="cmp"><span>across all hotels</span></div></div>
            </div>
            <div className="panel">
              <div className="tbl-wrap">
                <table>
                  <thead>
                    <tr><th>Hotel</th><th className="l">Type</th><th>Rooms</th><th>Occ next 7 days</th><th>Left on table, 90 days</th><th>Price alerts</th><th>Est. upside</th><th>Parity issues</th><th>Reviews waiting</th><th></th></tr>
                  </thead>
                  <tbody>
                    {rows.map(({ hotel: h, summary: s }) => (
                      <tr key={h.id}>
                        <td><b>{h.name}</b><div className="note">{h.city}</div></td>
                        <td className="l">{h.kind}</td>
                        <td>{s.cap}</td>
                        <td>{pct(s.occ7)}</td>
                        <td className="down"><b>{lakh(s.leak)}</b></td>
                        <td>{s.alerts ? <Pill tone="bad">{s.alerts}</Pill> : <Pill>0</Pill>}</td>
                        <td>+{lakh(s.upside)}</td>
                        <td>{s.parity ? <Pill tone="bad">{s.parity}</Pill> : <Pill>0</Pill>}</td>
                        <td>{s.reviews ? <Pill tone="warn">{s.reviews}</Pill> : <Pill>0</Pill>}</td>
                        <td><button className="btn small primary" onClick={() => nav(`/h/${h.id}/today`)}>Open</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="note">One login for the revenue manager. Each hotel's owner sees only their own property.</p>
            </div>
            {user?.can.team && <AddHotel />}
          </>
        );
      }}
    </Q>
  );
}

function AddHotel() {
  const qc = useQueryClient();
  const toast = useToast();
  const nav = useNavigate();
  const templates = useQuery({ queryKey: ["templates"], queryFn: () => api.get<{ id: string; label: string; example: string }[]>("/templates") });
  const [f, setF] = useState({ name: "", city: "", template: "aravali" });
  const add = useMutation({
    mutationFn: () => api.post<Hotel>("/hotels", f),
    onSuccess: (h) => {
      toast(`${h.name} added`);
      qc.invalidateQueries({ queryKey: ["hotels"] });
      qc.invalidateQueries({ queryKey: ["portfolio"] });
      nav(`/h/${h.id}/today`);
    },
    onError: (e: Error) => toast(e.message),
  });
  return (
    <div className="panel">
      <h2>Add a hotel <small>starts on sample data until its PMS is connected</small></h2>
      <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <label className="field">Hotel name<input required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
        <label className="field">City<input required minLength={2} value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} /></label>
        <label className="field">
          Type
          <select value={f.template} onChange={(e) => setF({ ...f, template: e.target.value })}>
            {(templates.data ?? []).map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
          </select>
        </label>
        <div className="field" style={{ justifyContent: "flex-end" }}>
          <button className="btn primary" disabled={add.isPending}>Add hotel</button>
        </div>
      </form>
    </div>
  );
}
