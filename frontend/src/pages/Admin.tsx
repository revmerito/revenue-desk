import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import type { Hotel, User } from "../lib/types";
import { Pill, Q, Topbar } from "../components/Ui";

const ALL_HOTEL_ROLES = ["admin", "revenue_manager"];

function HotelChips({ hotels, value, onChange }: { hotels: Hotel[]; value: number[]; onChange: (v: number[]) => void }) {
  return (
    <div className="chips">
      {hotels.map((h) => (
        <label key={h.id}>
          <input type="checkbox" checked={value.includes(h.id)} onChange={(e) => onChange(e.target.checked ? [...value, h.id] : value.filter((x) => x !== h.id))} />
          {h.name}
        </label>
      ))}
    </div>
  );
}

export function Team() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const team = useQuery({ queryKey: ["team"], queryFn: () => api.get<User[]>("/team") });
  const roles = useQuery({ queryKey: ["roles"], queryFn: () => api.get<{ id: string; label: string }[]>("/roles") });
  const hotels = useQuery({ queryKey: ["hotels"], queryFn: () => api.get<Hotel[]>("/hotels") });
  const blank = { name: "", email: "", password: "", role: "gm", hotel_ids: [] as number[] };
  const [f, setF] = useState(blank);
  const done = (msg: string) => {
    toast(msg);
    qc.invalidateQueries({ queryKey: ["team"] });
  };
  const add = useMutation({ mutationFn: () => api.post<User>("/team", f), onSuccess: (u) => { setF(blank); done(`${u.name} added`); }, onError: (e: Error) => toast(e.message) });
  const edit = useMutation({
    mutationFn: (v: { id: number; patch: Partial<User> }) => api.patch<User>(`/team/${v.id}`, v.patch),
    onSuccess: () => done("Saved"),
    onError: (e: Error) => toast(e.message),
  });
  const hs = hotels.data ?? [];
  const rl = roles.data ?? [];
  return (
    <>
      <Topbar right={user?.org.name} />
      <div className="head"><div><h1>Team & access</h1><p>Who can sign in, what they can see, and who can change prices</p></div></div>
      <Q q={team}>
        {(members) => (
          <div className="panel">
            <div className="tbl-wrap">
              <table>
                <thead><tr><th>Name</th><th className="l">Email</th><th className="l">Role</th><th className="l">Hotels</th><th>Status</th></tr></thead>
                <tbody>
                  {members.map((m) => (
                    <tr key={m.id}>
                      <td><b>{m.name}</b></td>
                      <td className="l">{m.email}</td>
                      <td className="l">
                        <select value={m.role} disabled={m.id === user?.id} onChange={(e) => edit.mutate({ id: m.id, patch: { role: e.target.value } })}>
                          {rl.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
                        </select>
                      </td>
                      <td className="l" style={{ whiteSpace: "normal" }}>
                        {ALL_HOTEL_ROLES.includes(m.role) ? <span className="note">All hotels</span> : (
                          <HotelChips hotels={hs} value={m.hotel_ids} onChange={(v) => edit.mutate({ id: m.id, patch: { hotel_ids: v } })} />
                        )}
                      </td>
                      <td>
                        {m.id === user?.id ? <Pill tone="good">You</Pill> : (
                          <button className="btn small" onClick={() => edit.mutate({ id: m.id, patch: { is_active: !m.is_active } })}>
                            {m.is_active ? "Deactivate" : "Reactivate"}
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Q>
      <div className="panel">
        <h2>Add a person <small>share the email and password with them; they can sign in right away</small></h2>
        <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
          <label className="field">Name<input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label className="field">Email<input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
          <label className="field">Temporary password<input type="password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></label>
          <label className="field">
            Role
            <select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>
              {rl.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
            </select>
          </label>
          {!ALL_HOTEL_ROLES.includes(f.role) && (
            <div className="field" style={{ gridColumn: "1/-1" }}>
              Hotels they can open
              <HotelChips hotels={hs} value={f.hotel_ids} onChange={(v) => setF({ ...f, hotel_ids: v })} />
            </div>
          )}
          <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={add.isPending}>Add person</button></div>
        </form>
        <p className="note" style={{ marginTop: 10 }}>Admin and revenue manager see every hotel. GM, owner and front office see only the hotels ticked. Admin and revenue manager can change hotel settings and connect STAAH; only admin manages the team.</p>
      </div>
    </>
  );
}
