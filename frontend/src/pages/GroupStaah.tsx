import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useToast } from "../lib/toast";
import { ago } from "../lib/format";
import type { DiscoveredProperty, GroupStaah as GroupStaahData } from "../lib/types";
import { Pill, Q } from "../components/Ui";

function expiresIn(iso: string | null) {
  if (!iso) return "—";
  const h = (new Date(iso).getTime() - Date.now()) / 3_600_000;
  if (h <= 0) return "expired";
  return h < 1 ? `in ${Math.max(1, Math.round(h * 60))} min` : `in ${Math.round(h)} hr`;
}

/** One STAAH login for the whole group. Admins connect once; every hotel uses the token with its own propid. */
export default function GroupStaah() {
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["group-staah"], queryFn: () => api.get<GroupStaahData>("/staah") });
  const [tab, setTab] = useState<"login" | "partner">("login");
  const [login, setLogin] = useState({ property_id: "", username: "", password: "" });
  const [otp, setOtp] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [partner, setPartner] = useState({ client_id: "", client_secret: "" });
  const [found, setFound] = useState<DiscoveredProperty[] | null>(null);
  const [pick, setPick] = useState<Record<string, boolean>>({});

  const refresh = () => { qc.invalidateQueries({ queryKey: ["group-staah"] }); qc.invalidateQueries({ queryKey: ["hotels"] }); qc.invalidateQueries({ queryKey: ["portfolio"] }); };
  const err = (e: Error) => toast(e.message);
  const doLogin = useMutation({ mutationFn: () => api.post<{ status: string; otp_token: string }>("/staah/login", login), onError: err,
    onSuccess: (d) => { if (d.status === "otp_required") { setPending(d.otp_token); toast("STAAH sent a one-time code"); } else { setPending(null); setLogin({ property_id: "", username: "", password: "" }); toast("Logged in to STAAH"); refresh(); } } });
  const doOtp = useMutation({ mutationFn: () => api.post("/staah/login/otp", { otp, otp_token: pending }), onError: err,
    onSuccess: () => { setPending(null); setOtp(""); setLogin({ property_id: "", username: "", password: "" }); toast("Logged in to STAAH"); refresh(); } });
  const doPartner = useMutation({ mutationFn: () => api.put("/staah/partner", partner), onError: err, onSuccess: () => { toast("Group Partner credentials saved"); setPartner({ client_id: "", client_secret: "" }); refresh(); } });
  const disconnect = useMutation({ mutationFn: () => api.del("/staah"), onError: err, onSuccess: () => { toast("Group STAAH login removed"); setFound(null); refresh(); } });
  const discover = useMutation({ mutationFn: () => api.post<{ properties: DiscoveredProperty[] }>("/staah/discover"), onError: err,
    onSuccess: (d) => { setFound(d.properties); setPick(Object.fromEntries(d.properties.map((p) => [p.max_id, true]))); toast(`${d.properties.length} properties found`); } });
  const doImport = useMutation({
    mutationFn: () => api.post<{ message: string }>("/staah/import", { properties: (found ?? []).filter((p) => pick[p.max_id]).map((p) => ({ max_id: p.max_id, name: p.name, propid: p.propid })) }),
    onError: err, onSuccess: (d) => { toast(d.message); setFound(null); refresh(); },
  });

  return (
    <Q q={q}>
      {(s) => (
        <>
          <div className="panel">
            <h2>Group STAAH login <small>one login for every property · read only</small></h2>
            {s.session ? (
              <>
                <div className="mini" style={{ gridTemplateColumns: "repeat(4,minmax(0,1fr))" }}>
                  <div><b><Pill tone={s.session.status === "ok" ? "good" : s.session.status === "new" ? "warn" : "bad"}>{s.session.status}</Pill></b><span>{s.session.mode === "web" ? "STAAH login" : "Partner API"}</span></div>
                  <div><b>{s.hotels.filter((h) => h.connected).length}/{s.hotels.length}</b><span>Hotels linked</span></div>
                  <div><b>{expiresIn(s.session.expires_at)}</b><span>Login expires</span></div>
                  <div><b>{s.session.saved_by}</b><span>Signed in {ago(s.session.saved_at)}</span></div>
                </div>
                {s.session.last_error && <div className="error-box" style={{ marginTop: 10 }}>{s.session.last_error}</div>}
                <div className="row" style={{ marginTop: 12 }}>
                  {s.session.mode === "web" && <button className="btn primary" disabled={discover.isPending} onClick={() => discover.mutate()}>{discover.isPending ? "Looking…" : "Discover properties"}</button>}
                  <button className="btn" onClick={() => disconnect.mutate()}>Sign out of STAAH</button>
                </div>
                {s.session.mode === "web" && <p className="note" style={{ marginTop: 8 }}>The login token lasts about 24 hours. Sign in again when it expires; every hotel keeps working automatically until then.</p>}
              </>
            ) : <p className="note">Not connected. Sign in once below to connect every property.</p>}
          </div>

          {found && (
            <div className="panel">
              <h2>Properties in STAAH <small>choose which to add as hotels</small></h2>
              <div className="tbl-wrap">
                <table>
                  <thead><tr><th></th><th className="l">Name</th><th>Max ID</th><th>propid</th><th>Status</th></tr></thead>
                  <tbody>
                    {found.map((p) => (
                      <tr key={p.max_id}>
                        <td><input type="checkbox" checked={!!pick[p.max_id]} onChange={(e) => setPick({ ...pick, [p.max_id]: e.target.checked })} /></td>
                        <td className="l">{p.name}</td>
                        <td>{p.max_id}</td>
                        <td>{p.propid ? <Pill tone="good">found</Pill> : <Pill tone="warn">missing</Pill>}</td>
                        <td>{p.existing_hotel_id ? <span className="note">already a hotel</span> : "new"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="row" style={{ marginTop: 10 }}>
                <button className="btn primary" disabled={doImport.isPending} onClick={() => doImport.mutate()}>Add {Object.values(pick).filter(Boolean).length} hotels</button>
                <button className="btn" onClick={() => setFound(null)}>Cancel</button>
              </div>
            </div>
          )}

          <div className="panel">
            <h2>{s.session ? "Replace group connection" : "Connect STAAH"}</h2>
            <div className="seg" role="group" aria-label="Connection type" style={{ marginBottom: 10 }}>
              <button aria-pressed={tab === "login"} onClick={() => setTab("login")}>STAAH login</button>
              <button aria-pressed={tab === "partner"} onClick={() => setTab("partner")}>Partner API</button>
            </div>
            {tab === "login" ? (
              pending ? (
                <form className="form" onSubmit={(e) => { e.preventDefault(); doOtp.mutate(); }}>
                  <label className="field">One-time code<input autoComplete="one-time-code" inputMode="numeric" required value={otp} onChange={(e) => setOtp(e.target.value)} /></label>
                  <div className="field" style={{ justifyContent: "flex-end", gap: 8 }}>
                    <button type="button" className="btn" onClick={() => { setPending(null); setOtp(""); }}>Back</button>
                    <button className="btn primary" disabled={doOtp.isPending}>Verify & connect</button>
                  </div>
                </form>
              ) : (
                <>
                  <p className="note">Your team signs in to STAAH here, once, with an account that can see every property (a group / superadmin login). Revenue Desk keeps only the session token; the password is never stored. Read only.</p>
                  <form className="form" onSubmit={(e) => { e.preventDefault(); doLogin.mutate(); }}>
                    <label className="field">Property ID <span className="note">(blank for a group login)</span><input autoComplete="off" value={login.property_id} onChange={(e) => setLogin({ ...login, property_id: e.target.value })} /></label>
                    <label className="field">STAAH username<input autoComplete="off" required value={login.username} onChange={(e) => setLogin({ ...login, username: e.target.value })} /></label>
                    <label className="field">STAAH password<input type="password" autoComplete="off" required value={login.password} onChange={(e) => setLogin({ ...login, password: e.target.value })} /></label>
                    <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={doLogin.isPending}>{doLogin.isPending ? "Signing in…" : "Sign in to STAAH"}</button></div>
                  </form>
                  <p className="note">If STAAH answers with a reCAPTCHA, a login from outside STAAH's own site can't pass it — use the Partner API.</p>
                </>
              )
            ) : (
              <>
                <p className="note">Once STAAH enables the Third Party Partner API for the group, one client ID / secret covers every hotel. No OTP, no captcha, no daily re-login. Endpoint URLs go in the server settings (<code>RD_STAAH_PARTNER_*</code>).</p>
                <form className="form" onSubmit={(e) => { e.preventDefault(); doPartner.mutate(); }}>
                  <label className="field">Client ID<input className="secret" autoComplete="off" required value={partner.client_id} onChange={(e) => setPartner({ ...partner, client_id: e.target.value })} /></label>
                  <label className="field">Client secret<input className="secret" type="password" autoComplete="off" required value={partner.client_secret} onChange={(e) => setPartner({ ...partner, client_secret: e.target.value })} /></label>
                  <div className="field" style={{ justifyContent: "flex-end" }}><button className="btn primary" disabled={doPartner.isPending}>Save credentials</button></div>
                </form>
              </>
            )}
            <p className="note">Stored encrypted on the server and never shown again.</p>
          </div>

          {s.hotels.length > 0 && (
            <div className="panel">
              <h2>Hotels <small>each uses the group login with its own propid</small></h2>
              <div className="tbl-wrap">
                <table>
                  <thead><tr><th className="l">Hotel</th><th>Max ID</th><th>propid</th><th>Linked</th></tr></thead>
                  <tbody>
                    {s.hotels.map((h) => (
                      <tr key={h.id}>
                        <td className="l">{h.name}</td>
                        <td>{h.max_id ?? "—"}</td>
                        <td>{h.has_propid ? <Pill tone="good">set</Pill> : <Pill tone="warn">missing</Pill>}</td>
                        <td>{h.connected ? <Pill tone="good">yes</Pill> : <Pill>no</Pill>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="note">A hotel is ready to sync when its Max ID and propid are set and it is linked. Discover fills these automatically; otherwise set them on each hotel's Settings → Property and press "Use group login" on Data sources.</p>
            </div>
          )}
        </>
      )}
    </Q>
  );
}
