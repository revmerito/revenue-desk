import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";

function Brand() {
  return (
    <div className="brand">
      <div className="mark">R</div>
      <div>
        <b>Revenue Desk</b>
        <small>Revenue management for independent hotels</small>
      </div>
    </div>
  );
}

export function Login() {
  const { user, login } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      await login(email, password);
      nav("/");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="auth-wrap">
      <form className="auth" onSubmit={submit}>
        <Brand />
        <div className="panel">
          <h1>Sign in</h1>
          {err && <div className="err">{err}</div>}
          <label className="field">
            Email
            <input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="field">
            Password
            <input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <button className="btn primary block" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
          <div className="hint">
            Demo: <b>demo@revenuedesk.app</b> / <b>demo1234</b> (revenue manager, all hotels) or <b>owner@revenuedesk.app</b> / <b>demo1234</b> (owner, one hotel)
          </div>
          <p className="note">
            New here? <Link to="/signup">Create an account</Link>
          </p>
        </div>
      </form>
    </div>
  );
}

export function Signup() {
  const { user, signup } = useAuth();
  const nav = useNavigate();
  const [f, setF] = useState({ org_name: "", name: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/" replace />;
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      await signup(f);
      nav("/portfolio");
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="auth-wrap">
      <form className="auth" onSubmit={submit}>
        <Brand />
        <div className="panel">
          <h1>Create your account</h1>
          {err && <div className="err">{err}</div>}
          <label className="field">Company or hotel group<input required minLength={2} value={f.org_name} onChange={set("org_name")} /></label>
          <label className="field">Your name<input required value={f.name} onChange={set("name")} /></label>
          <label className="field">Work email<input type="email" required value={f.email} onChange={set("email")} /></label>
          <label className="field">Password (8+ characters)<input type="password" required minLength={8} value={f.password} onChange={set("password")} /></label>
          <button className="btn primary block" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
          <p className="note">Your workspace starts with 3 sample hotels so you can try every screen. Add your own hotels from the portfolio.</p>
          <p className="note">
            Already have an account? <Link to="/login">Sign in</Link>
          </p>
        </div>
      </form>
    </div>
  );
}
