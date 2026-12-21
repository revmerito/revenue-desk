import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useHotel } from "../lib/hotel";
import { useToast } from "../lib/toast";
import { MON, ago } from "../lib/format";
import type { BudgetRow, ChannelSetting, EventRow, Hotel, RoomSetting, StaahStatus } from "../lib/types";
import { PageHead, Pill, Q } from "../components/Ui";

const TABS = [
  ["property", "Property"],
  ["sources", "Data sources"],
  ["rooms", "Room types"],
  ["channels", "Channels"],
  ["budget", "Budget"],
  ["events", "Events"],
  ["activity", "Activity"],
] as const;

/** Writes to our API, then refreshes everything for this hotel. */
function useSave<V>(fn: (v: V) => Promise<unknown>, msg?: string) {
  const { hid } = useHotel();
  const qc = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: fn,
    onSuccess: (res) => {
      const m = (res as { message?: string })?.message ?? msg;
      if (m) toast(m);
      qc.invalidateQueries({ queryKey: ["hotel", hid] });
      qc.invalidateQueries({ queryKey: ["hotels"] });
      qc.invalidateQueries({ queryKey: ["portfolio"] });
    },
    onError: (e: Error) => toast(e.message),
  });
}

export default function Settings() {
  const { meta } = useHotel();
  const [sp, setSp] = useSearchParams();
  const tab = sp.get("tab") ?? "property";
  return (
    <>
      <PageHead title="Hotel settings" sub={`${meta.name} · profile, data sources and the inputs every number depends on`} />
      <div className="tabs" role="tablist">
        {TABS.map(([id, label]) => (
          <button key={id} aria-current={tab === id} onClick={() => setSp({ tab: id })}>
            {label}
            {id === "property" && meta.gaps.some((g) => g.key === "limits") ? " •" : ""}
          </button>
        ))}
      </div>
      {tab === "property" && <Property />}
      {tab === "sources" && <Sources />}
      {tab === "rooms" && <Rooms />}
      {tab === "channels" && <ChannelsTab />}
      {tab === "budget" && <Budget />}
      {tab === "events" && <Events />}
      {tab === "activity" && <Activity />}
    </>
  );
}

// ------------------------------------------------------------------ property
function Property() {
  const { hid, meta } = useHotel();
  const init = () => ({ name: meta.name, city: meta.city, kind: meta.kind, timezone: meta.timezone, floor: meta.floor ?? "", ceiling: meta.ceiling ?? "",
    staah_max_id: meta.staah_max_id ?? "", staah_property_id: meta.staah_property_id ?? "" });
  const [f, setF] = useState(init);
  useEffect(() => setF(init()), [meta]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = useSave(() => api.patch<Hotel>(`/hotels/${hid}`, {
    ...f, floor: f.floor === "" ? null : Number(f.floor), ceiling: f.ceiling === "" ? null : Number(f.ceiling),
    staah_max_id: f.staah_max_id || null, staah_property_id: f.staah_property_id || null,
  }), "Hotel settings saved");
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  return (
    <div className="panel">
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(undefined); }}>
        <label className="field">Hotel name<input required value={f.name} onChange={set("name")} /></label>
        <label className="field">City<input required value={f.city} onChange={set("city")} /></label>
        <label className="field">Type<input value={f.kind} onChange={set("kind")} /></label>
        <label className="field">Timezone<input value={f.timezone} onChange={set("timezone")} /></label>
        <label className="field">Price floor (₹)<input type="number" step={100} value={f.floor} onChange={set("floor")} /></label>
        <label className="field">Price ceiling (₹)<input type="number" step={100} value={f.ceiling} onChange={set("ceiling")} /></label>
        <label className="field">STAAH Max ID<input value={f.staah_max_id} onChange={set("staah_max_id")} /></label>
        <label className="field">STAAH property ID<input value={f.staah_property_id} onChange={set("staah_property_id")} /></label>
        <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={save.isPending}>Save</button></div>
      </form>
      <p className="note" style={{ marginTop: 10 }}>The STAAH Max ID is the number in STAAH Max page addresses and on the property switcher (for example 7374).</p>
    </div>
  );
}

// ------------------------------------------------------------------ data sources
function Sources() {
  const { hid, meta } = useHotel();
  const { user } = useAuth();
  const q = useQuery({
    queryKey: ["hotel", hid, "staah"],
    queryFn: () => api.get<StaahStatus>(`/hotels/${hid}/staah`),
    refetchInterval: (qq) => (qq.state.data?.running ? 3000 : false),
  });
  const [mode, setMode] = useState<"login" | "paste" | "partner">("login");
  const [f, setF] = useState({ token: "", propid: "", property_auth_key: "", client_id: "", client_secret: "" });
  const [login, setLogin] = useState({ property_id: "", username: "", password: "" });
  const [otp, setOtp] = useState("");
  const [pending, setPending] = useState<{ otp_token: string; propid: string | null; property_auth_key: string | null } | null>(null);
  const [months, setMonths] = useState(24);
  const connect = useSave(() => api.put(`/hotels/${hid}/staah`, { mode: "web", ...f }));
  const connectPartner = useSave(() => api.put(`/hotels/${hid}/staah`, { mode: "partner", client_id: f.client_id, client_secret: f.client_secret }));
  const doLogin = useSave(() => api.post<{ status: string; otp_token: string; propid: string | null; property_auth_key: string | null }>(`/hotels/${hid}/staah/web-login`, { ...login, property_id: login.property_id || meta.staah_property_id || meta.staah_max_id }));
  const doOtp = useSave(() => api.post(`/hotels/${hid}/staah/web-login/otp`, { otp, otp_token: pending?.otp_token, propid: pending?.propid, property_auth_key: pending?.property_auth_key }));
  const sync = useSave((body: { kinds: string[]; history_months?: number }) => api.post(`/hotels/${hid}/staah/sync`, body));
  const disconnect = useSave(() => api.del(`/hotels/${hid}/staah`));
  useEffect(() => { if (connect.isSuccess || connectPartner.isSuccess) setF({ token: "", propid: "", property_auth_key: "", client_id: "", client_secret: "" }); }, [connect.isSuccess, connectPartner.isSuccess]);
  useEffect(() => {
    const d = doLogin.data as { status: string; otp_token: string; propid: string | null; property_auth_key: string | null } | undefined;
    if (doLogin.isSuccess && d?.status === "otp_required") setPending({ otp_token: d.otp_token, propid: d.propid, property_auth_key: d.property_auth_key });
    if (doLogin.isSuccess && d?.status === "connected") { setPending(null); setLogin({ property_id: "", username: "", password: "" }); }
  }, [doLogin.isSuccess, doLogin.data]);
  useEffect(() => { if (doOtp.isSuccess) { setPending(null); setOtp(""); setLogin({ property_id: "", username: "", password: "" }); } }, [doOtp.isSuccess]);
  return (
    <Q q={q}>
      {(s) => {
        const c = s.connection;
        return (
          <>
            <div className="panel">
              <h2>STAAH <small>bookings, rates, inventory and restrictions · read only</small></h2>
              {!s.max_id && <p className="note"><Pill tone="warn">Needed</Pill> Enter the STAAH Max ID on the Property tab first.</p>}
              {c ? (
                <div className="mini" style={{ gridTemplateColumns: "repeat(4,minmax(0,1fr))" }}>
                  <div><b><Pill tone={c.status === "ok" ? "good" : c.status === "new" ? "warn" : "bad"}>{c.status}</Pill></b><span>{c.mode === "web" ? "Pasted web session (test)" : "Partner API"}</span></div>
                  <div><b>{c.last_bookings_at ? ago(c.last_bookings_at) : "—"}</b><span>Bookings synced</span></div>
                  <div><b>{c.last_ari_at ? ago(c.last_ari_at) : "—"}</b><span>Rates synced</span></div>
                  <div><b>{c.history_from ?? "—"}</b><span>Bookings pulled from</span></div>
                </div>
              ) : <p className="note">Not connected.</p>}
              {c?.last_error && <div className="error-box" style={{ marginTop: 10 }}>{c.last_error}</div>}
              {c && user?.can.settings && (
                <div className="row" style={{ marginTop: 12, flexWrap: "wrap" }}>
                  <button className="btn primary" disabled={s.running || sync.isPending} onClick={() => sync.mutate({ kinds: ["setup", "ari", "bookings", "snapshot"] })}>
                    {s.running ? "Sync running…" : "Sync now"}
                  </button>
                  <span className="row">
                    <select className="inline-input" style={{ width: 120 }} value={months} onChange={(e) => setMonths(Number(e.target.value))}>
                      {[3, 6, 12, 24].map((m) => <option key={m} value={m}>{m} months</option>)}
                    </select>
                    <button className="btn" disabled={s.running || sync.isPending} onClick={() => sync.mutate({ kinds: ["history"], history_months: months })}>Pull booking history</button>
                  </span>
                  <button className="btn" onClick={() => disconnect.mutate(undefined)}>Disconnect</button>
                </div>
              )}
              {c && <p className="note" style={{ marginTop: 8 }}>Saved by {c.saved_by} {ago(c.saved_at)}. The worker (<code>python -m app.worker</code>) syncs bookings every 15 minutes and rates every hour.</p>}
            </div>

            {user?.can.settings && (
              <div className="panel">
                <h2>{c ? "Replace connection" : "Connect STAAH"}</h2>
                <div className="seg" role="group" aria-label="Connection type" style={{ marginBottom: 10 }}>
                  <button aria-pressed={mode === "login"} onClick={() => setMode("login")}>STAAH login</button>
                  <button aria-pressed={mode === "paste"} onClick={() => setMode("paste")}>Paste headers</button>
                  <button aria-pressed={mode === "partner"} onClick={() => setMode("partner")}>Partner API</button>
                </div>

                {mode === "login" && (
                  pending ? (
                    <>
                      <p className="note">STAAH sent a one-time code to the login's email / phone. Enter it to finish.</p>
                      <form className="form" onSubmit={(e) => { e.preventDefault(); doOtp.mutate(undefined); }}>
                        <label className="field">One-time code<input autoComplete="one-time-code" inputMode="numeric" required value={otp} onChange={(e) => setOtp(e.target.value)} /></label>
                        <div className="field" style={{ justifyContent: "flex-end", gap: 8 }}>
                          <button type="button" className="btn" onClick={() => { setPending(null); setOtp(""); }}>Back</button>
                          <button className="btn primary" disabled={doOtp.isPending}>Verify & connect</button>
                        </div>
                      </form>
                    </>
                  ) : (
                    <>
                      <p className="note">Your team signs in to STAAH here, without opening STAAH. Revenue Desk forwards the login to STAAH and keeps only the session token; the password is never stored. Read only. The token lasts about 24 hours, so a re-login is needed about once a day until the Partner API is enabled.</p>
                      <form className="form" onSubmit={(e) => { e.preventDefault(); doLogin.mutate(undefined); }}>
                        <label className="field">Property ID<input autoComplete="off" placeholder={meta.staah_property_id || meta.staah_max_id || ""} value={login.property_id} onChange={(e) => setLogin({ ...login, property_id: e.target.value })} /></label>
                        <label className="field">STAAH username<input autoComplete="off" required value={login.username} onChange={(e) => setLogin({ ...login, username: e.target.value })} /></label>
                        <label className="field">STAAH password<input type="password" autoComplete="off" required value={login.password} onChange={(e) => setLogin({ ...login, password: e.target.value })} /></label>
                        <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={doLogin.isPending}>{doLogin.isPending ? "Signing in…" : "Sign in to STAAH"}</button></div>
                      </form>
                      <p className="note">If STAAH answers with a reCAPTCHA, a login from outside STAAH's own site can't pass it — use Partner API for that property.</p>
                    </>
                  )
                )}

                {mode === "paste" && (
                  <>
                    <p className="note">Alternative: log in to STAAH Max in your browser, open DevTools → Network, click any request to <code>max-api.staah.net</code> and copy the request headers <b>authorization</b> (the whole "Bearer …" value) and <b>propid</b>, plus <b>propertyAuthKey</b> if that request has it.</p>
                    <form className="form" onSubmit={(e) => { e.preventDefault(); connect.mutate(undefined); }}>
                      <label className="field" style={{ gridColumn: "1/-1" }}>Authorization header<input className="secret" type="password" autoComplete="off" required value={f.token} onChange={(e) => setF({ ...f, token: e.target.value })} /></label>
                      <label className="field" style={{ gridColumn: "1/-1" }}>propid header<input className="secret" type="password" autoComplete="off" required value={f.propid} onChange={(e) => setF({ ...f, propid: e.target.value })} /></label>
                      <label className="field" style={{ gridColumn: "1/-1" }}>propertyAuthKey header (only if the request has one)<input className="secret" type="password" autoComplete="off" value={f.property_auth_key} onChange={(e) => setF({ ...f, property_auth_key: e.target.value })} /></label>
                      <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={connect.isPending || !meta.staah_max_id}>Save connection</button></div>
                    </form>
                  </>
                )}

                {mode === "partner" && (
                  <>
                    <p className="note">Once STAAH switches on the Third Party Partner API (and Support Booking), generate the client ID and secret on STAAH's Partner API page and approve the server's IP there. No OTP, no captcha, no daily re-login; one group credential covers every hotel. Endpoint URLs go in the server settings (<code>RD_STAAH_PARTNER_*</code>).</p>
                    <form className="form" onSubmit={(e) => { e.preventDefault(); connectPartner.mutate(undefined); }}>
                      <label className="field">Client ID<input className="secret" autoComplete="off" required value={f.client_id} onChange={(e) => setF({ ...f, client_id: e.target.value })} /></label>
                      <label className="field">Client secret<input className="secret" type="password" autoComplete="off" required value={f.client_secret} onChange={(e) => setF({ ...f, client_secret: e.target.value })} /></label>
                      <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={connectPartner.isPending}>Save connection</button></div>
                    </form>
                  </>
                )}
                <p className="note">Stored encrypted on the server and never shown again.</p>
              </div>
            )}

            <div className="panel">
              <h2>Sync runs</h2>
              {s.runs.length === 0 ? <p className="note">No runs yet.</p> : (
                <div className="tbl-wrap">
                  <table>
                    <thead><tr><th>Started</th><th>Job</th><th>Status</th><th>Rows</th><th>Calls</th><th className="l">Message</th></tr></thead>
                    <tbody>
                      {s.runs.map((r) => (
                        <tr key={r.id}>
                          <td>{ago(r.started_at)}</td>
                          <td>{r.kind}</td>
                          <td><Pill tone={r.status === "ok" ? "good" : r.status === "running" ? "warn" : "bad"}>{r.status}</Pill></td>
                          <td>{r.rows}</td>
                          <td>{r.calls}</td>
                          <td className="l" style={{ whiteSpace: "normal" }}>{r.message ?? ""}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        );
      }}
    </Q>
  );
}

// ------------------------------------------------------------------ room types
function Rooms() {
  const { hid } = useHotel();
  const { user } = useAuth();
  const q = useQuery({ queryKey: ["hotel", hid, "rooms"], queryFn: () => api.get<RoomSetting[]>(`/hotels/${hid}/rooms`) });
  const save = useSave((v: { id: number; patch: Partial<RoomSetting> }) => api.patch(`/hotels/${hid}/rooms/${v.id}`, v.patch), "Saved");
  const ro = !user?.can.settings;
  return (
    <Q q={q}>
      {(rows) => rows.length === 0 ? <p className="note">Room types arrive with the first STAAH sync.</p> : (
        <div className="panel">
          <div className="tbl-wrap">
            <table>
              <thead><tr><th className="l">Room type</th><th>STAAH ID</th><th className="l">Kind</th><th>Rooms</th><th>Counted</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id}>
                    <td className="l">{r.name}</td>
                    <td>{r.staah_room_id}</td>
                    <td className="l">{r.parent ? <span className="note">package of {rows.find((x) => x.staah_room_id === r.parent)?.name ?? r.parent}</span> : "Base room"}</td>
                    <td>
                      {r.parent ? "—" : (
                        <input className="inline-input" type="number" min={0} disabled={ro} defaultValue={r.count ?? ""}
                          onBlur={(e) => { const v = e.target.value === "" ? null : Number(e.target.value); if (v !== r.count) save.mutate({ id: r.id, patch: { count: v } }); }} />
                      )}
                    </td>
                    <td><input type="checkbox" disabled={ro || !!r.parent} checked={r.active && !r.parent} onChange={(e) => save.mutate({ id: r.id, patch: { active: e.target.checked } })} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">Capacity = rooms of the ticked base room types. Packages sell the same physical rooms, so they are not counted twice. Counts come from STAAH inventory; correct them here if needed.</p>
        </div>
      )}
    </Q>
  );
}

// ------------------------------------------------------------------ channels
function ChannelsTab() {
  const { hid } = useHotel();
  const { user } = useAuth();
  const q = useQuery({ queryKey: ["hotel", hid, "channel-settings"], queryFn: () => api.get<ChannelSetting[]>(`/hotels/${hid}/channel-settings`) });
  const save = useSave((v: { id: number; patch: Record<string, unknown> }) => api.patch(`/hotels/${hid}/channel-settings/${v.id}`, v.patch), "Saved");
  const ro = !user?.can.settings;
  return (
    <Q q={q}>
      {(rows) => rows.length === 0 ? <p className="note">Channels arrive with the first STAAH sync.</p> : (
        <div className="panel">
          <div className="tbl-wrap">
            <table>
              <thead><tr><th className="l">Channel</th><th>STAAH ID</th><th>Commission %</th><th>18% GST on commission is a cost</th></tr></thead>
              <tbody>
                {rows.map((c) => (
                  <tr key={c.id}>
                    <td className="l">{c.name}{!c.enabled && <span className="note"> · disabled in STAAH</span>}</td>
                    <td>{c.staah_channel_id}</td>
                    <td>
                      <input className="inline-input" type="number" min={0} max={60} step={0.5} disabled={ro} defaultValue={c.commission_pct == null ? "" : +(c.commission_pct * 100).toFixed(2)}
                        onBlur={(e) => {
                          const v = e.target.value;
                          if (v === "" && c.commission_pct != null) save.mutate({ id: c.id, patch: { clear_commission: true } });
                          else if (v !== "" && Number(v) / 100 !== c.commission_pct) save.mutate({ id: c.id, patch: { commission_pct: Number(v) / 100 } });
                        }} />
                    </td>
                    <td><input type="checkbox" disabled={ro} checked={c.gst_on_commission} onChange={(e) => save.mutate({ id: c.id, patch: { gst_on_commission: e.target.checked } })} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">Enter the contract commission once per channel; use 0 for direct and walk-in. Untick GST if the hotel claims input credit (rooms above ₹7,500).</p>
        </div>
      )}
    </Q>
  );
}

// ------------------------------------------------------------------ budget
function Budget() {
  const { hid, meta } = useHotel();
  const { user } = useAuth();
  const q = useQuery({ queryKey: ["hotel", hid, "budgets"], queryFn: () => api.get<BudgetRow[]>(`/hotels/${hid}/budgets`) });
  const t = new Date(meta.today);
  const months = Array.from({ length: 12 }, (_, i) => {
    const d = new Date(t.getFullYear(), t.getMonth() + i, 1);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
  });
  const [rows, setRows] = useState<Record<string, { occ: string; adr: string }>>({});
  useEffect(() => {
    if (!q.data) return;
    const m: Record<string, { occ: string; adr: string }> = {};
    for (const k of months) {
      const b = q.data.find((x) => x.month === k);
      m[k] = { occ: b?.occ == null ? "" : String(Math.round(b.occ * 100)), adr: b?.adr == null ? "" : String(b.adr) };
    }
    setRows(m);
  }, [q.data]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = useSave(() => api.put(`/hotels/${hid}/budgets`, months.map((k) => ({
    month: k, occ: rows[k]?.occ ? Number(rows[k].occ) / 100 : null, adr: rows[k]?.adr ? Number(rows[k].adr) : null,
  }))), "Budget saved");
  const ro = !user?.can.settings;
  return (
    <Q q={q}>
      {() => (
        <div className="panel">
          <div className="tbl-wrap">
            <table>
              <thead><tr><th className="l">Month</th><th>Occupancy %</th><th>ADR (₹)</th><th>RevPAR</th></tr></thead>
              <tbody>
                {months.map((k) => {
                  const r = rows[k] ?? { occ: "", adr: "" };
                  const [y, m] = k.split("-").map(Number);
                  return (
                    <tr key={k}>
                      <td className="l">{MON[m - 1]} {y}</td>
                      <td><input className="inline-input" type="number" min={0} max={100} disabled={ro} value={r.occ} onChange={(e) => setRows({ ...rows, [k]: { ...r, occ: e.target.value } })} /></td>
                      <td><input className="inline-input" type="number" min={0} step={100} disabled={ro} value={r.adr} onChange={(e) => setRows({ ...rows, [k]: { ...r, adr: e.target.value } })} /></td>
                      <td>{r.occ && r.adr ? "₹" + Math.round((Number(r.occ) / 100) * Number(r.adr)).toLocaleString("en-IN") : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {!ro && <div className="row" style={{ marginTop: 10 }}><button className="btn primary" disabled={save.isPending} onClick={() => save.mutate(undefined)}>Save budget</button></div>}
        </div>
      )}
    </Q>
  );
}

// ------------------------------------------------------------------ events
function Events() {
  const { hid } = useHotel();
  const { user } = useAuth();
  const q = useQuery({ queryKey: ["hotel", hid, "events"], queryFn: () => api.get<EventRow[]>(`/hotels/${hid}/events`) });
  const blank = { name: "", date_from: "", date_to: "", impact: "med" };
  const [f, setF] = useState(blank);
  const add = useSave(() => api.post(`/hotels/${hid}/events`, { ...f, date_to: f.date_to || f.date_from }), "Event added");
  const del = useSave((id: number) => api.del(`/hotels/${hid}/events/${id}`));
  useEffect(() => { if (add.isSuccess) setF(blank); }, [add.isSuccess]); // eslint-disable-line react-hooks/exhaustive-deps
  const ro = !user?.can.settings;
  return (
    <>
      <Q q={q}>
        {(rows) => (
          <div className="panel">
            {rows.length === 0 ? <p className="note">No events yet. Holidays, long weekends, local festivals and big events nearby belong here; they mark the calendar and later feed the forecast.</p> : (
              <div className="tbl-wrap">
                <table>
                  <thead><tr><th className="l">Event</th><th>From</th><th>To</th><th>Impact</th><th></th></tr></thead>
                  <tbody>
                    {rows.map((e) => (
                      <tr key={e.id}>
                        <td className="l">{e.name}</td><td>{e.date_from}</td><td>{e.date_to}</td>
                        <td><Pill tone={e.impact === "high" ? "bad" : e.impact === "med" ? "warn" : "n"}>{e.impact}</Pill></td>
                        <td>{!ro && <button className="btn small" onClick={() => del.mutate(e.id)}>Remove</button>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </Q>
      {!ro && (
        <div className="panel">
          <h2>Add an event</h2>
          <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(undefined); }}>
            <label className="field">Name<input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
            <label className="field">From<input type="date" required value={f.date_from} onChange={(e) => setF({ ...f, date_from: e.target.value })} /></label>
            <label className="field">To<input type="date" value={f.date_to} onChange={(e) => setF({ ...f, date_to: e.target.value })} /></label>
            <label className="field">Impact
              <select value={f.impact} onChange={(e) => setF({ ...f, impact: e.target.value })}>
                <option value="low">Low</option><option value="med">Medium</option><option value="high">High</option>
              </select>
            </label>
            <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={add.isPending}>Add</button></div>
          </form>
        </div>
      )}
    </>
  );
}

// ------------------------------------------------------------------ activity
function Activity() {
  const { hid } = useHotel();
  const q = useQuery({ queryKey: ["hotel", hid, "audit"], queryFn: () => api.get<{ at: string; by: string; action: string; detail: Record<string, unknown> }[]>(`/hotels/${hid}/audit`) });
  return (
    <Q q={q}>
      {(rows) => (
        <div className="panel">
          {rows.length === 0 ? <p className="note">No changes yet.</p> : (
            <div className="tbl-wrap">
              <table>
                <thead><tr><th>When</th><th className="l">Who</th><th className="l">What</th><th className="l">Detail</th></tr></thead>
                <tbody>
                  {rows.map((r, i) => (
                    <tr key={i}>
                      <td>{ago(r.at)}</td><td className="l">{r.by}</td><td className="l">{r.action}</td>
                      <td className="l note" style={{ whiteSpace: "normal" }}>{Object.entries(r.detail).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`).join(" · ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </Q>
  );
}
