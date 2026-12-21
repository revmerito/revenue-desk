import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { lakh, pctN, sgn } from "../lib/format";
import type { Hotel, PortfolioData } from "../lib/types";
import { FreshChip, Pill, Q, Topbar } from "../components/Ui";

export default function Portfolio() {
  const q = useQuery({ queryKey: ["portfolio"], queryFn: () => api.get<PortfolioData>("/portfolio") });
  const { user } = useAuth();
  const nav = useNavigate();
  return (
    <Q q={q}>
      {(d) => {
        const rows = d.rows;
        const rooms = rows.reduce((a, r) => a + (r.summary.cap ?? 0), 0);
        return (
          <>
            <Topbar right={user?.org.name} />
            <div className="head">
              <div>
                <h1>All hotels</h1>
                <p>Every property you manage, on live data from its channel manager</p>
              </div>
            </div>
            {rows.length === 0 ? (
              <div className="empty">
                <h2>No hotels yet</h2>
                <p>Add your first hotel below, then connect STAAH on its Data sources tab.</p>
              </div>
            ) : (
              <>
                <div className="grid kpis">
                  <div className="panel kpi"><div className="label">Properties</div><div className="val">{rows.length}</div><div className="cmp"><span>{rooms ? `${rooms} rooms` : "room counts not set"}</span></div></div>
                  <div className="panel kpi"><div className="label">Room revenue · month to date</div><div className="val">{lakh(rows.reduce((a, r) => a + r.summary.mtd_revenue, 0))}</div><div className="cmp"><span>all hotels</span></div></div>
                  <div className="panel kpi"><div className="label">Pickup · last 24 hours</div><div className="val">{rows.reduce((a, r) => a + r.summary.pickup1, 0)} RN</div><div className="cmp"><span>net of cancellations</span></div></div>
                  <div className="panel kpi"><div className="label">Connected to STAAH</div><div className="val">{rows.filter((r) => r.summary.freshness.connected).length}/{rows.length}</div><div className="cmp"><span>hotels</span></div></div>
                </div>
                <div className="panel">
                  <div className="tbl-wrap">
                    <table>
                      <thead>
                        <tr><th>Hotel</th><th>Rooms</th><th>Occ next 7 nights</th><th>MTD occ</th><th>MTD revenue</th><th>Pickup 24h</th><th className="l">Data</th><th>Setup</th><th></th></tr>
                      </thead>
                      <tbody>
                        {rows.map(({ hotel: h, summary: s }) => (
                          <tr key={h.id}>
                            <td><b>{h.name}</b><div className="note">{h.city}</div></td>
                            <td>{s.cap ?? "—"}</td>
                            <td>{pctN(s.occ7)}</td>
                            <td>{pctN(s.mtd_occ)}</td>
                            <td>{lakh(s.mtd_revenue)}</td>
                            <td>{sgn(s.pickup1)}{s.pickup1}</td>
                            <td className="l"><FreshChip f={s.freshness} /></td>
                            <td>{s.gaps ? <Pill tone="warn">{s.gaps} to do</Pill> : <Pill tone="good">done</Pill>}</td>
                            <td><button className="btn small primary" onClick={() => nav(`/h/${h.id}/today`)}>Open</button></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            )}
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
  const [f, setF] = useState({ name: "", city: "", kind: "", staah_max_id: "", staah_property_id: "" });
  const add = useMutation({
    mutationFn: () => api.post<Hotel>("/hotels", { ...f, staah_max_id: f.staah_max_id || null, staah_property_id: f.staah_property_id || null }),
    onSuccess: (h) => {
      toast(`${h.name} added`);
      qc.invalidateQueries({ queryKey: ["hotels"] });
      qc.invalidateQueries({ queryKey: ["portfolio"] });
      nav(`/h/${h.id}/settings?tab=sources`);
    },
    onError: (e: Error) => toast(e.message),
  });
  return (
    <div className="panel">
      <h2>Add a hotel <small>starts empty; numbers appear once its STAAH data is synced</small></h2>
      <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <label className="field">Hotel name<input required minLength={2} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
        <label className="field">City<input required minLength={2} value={f.city} onChange={(e) => setF({ ...f, city: e.target.value })} /></label>
        <label className="field">Type<input placeholder="e.g. resort, 4 star" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })} /></label>
        <label className="field">STAAH Max ID<input placeholder="e.g. 7374" value={f.staah_max_id} onChange={(e) => setF({ ...f, staah_max_id: e.target.value })} /></label>
        <label className="field">STAAH property ID<input placeholder="optional" value={f.staah_property_id} onChange={(e) => setF({ ...f, staah_property_id: e.target.value })} /></label>
        <div className="field" style={{ justifyContent: "flex-end" }}>
          <button className="btn primary" disabled={add.isPending}>Add hotel</button>
        </div>
      </form>
    </div>
  );
}
