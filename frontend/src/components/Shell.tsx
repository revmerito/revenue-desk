import { useEffect } from "react";
import { Navigate, Outlet, useLocation, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { HotelProvider, useDayDrawer } from "../lib/hotel";
import { useToast } from "../lib/toast";
import type { Hotel, Meta } from "../lib/types";
import DayDrawer from "./DayDrawer";
import { ago } from "../lib/format";

const LAST = "rd-hotel";
const remembered = () => {
  try {
    return Number(localStorage.getItem(LAST)) || null;
  } catch {
    return null;
  }
};
const remember = (id: number) => {
  try {
    localStorage.setItem(LAST, String(id));
  } catch {
    /* ignore */
  }
};

export const HOTEL_VIEWS = [
  { id: "today", label: "Today", g: "Revenue" },
  { id: "leak", label: "Money left on table", g: "Revenue" },
  { id: "calendar", label: "Rate calendar", g: "Revenue" },
  { id: "pace", label: "Pace & pickup", g: "Revenue" },
  { id: "compset", label: "Compset & parity", g: "Revenue" },
  { id: "channels", label: "Channel mix", g: "Revenue" },
  { id: "group", label: "Group quote", g: "Revenue" },
  { id: "reports", label: "Reports", g: "Revenue" },
  { id: "reputation", label: "Reputation", g: "Guests" },
  { id: "content", label: "OTA content", g: "Guests" },
];

export default function Shell() {
  const { user, logout } = useAuth();
  const params = useParams();
  const loc = useLocation();
  const nav = useNavigate();
  const toast = useToast();
  const hotels = useQuery({ queryKey: ["hotels"], queryFn: () => api.get<Hotel[]>("/hotels") });

  const list = hotels.data ?? [];
  const routeHid = params.hid ? Number(params.hid) : null;
  const hid = routeHid ?? (list.find((h) => h.id === remembered())?.id || list[0]?.id || null);
  const meta = useQuery({ queryKey: ["hotel", hid, "meta"], queryFn: () => api.get<Meta>(`/hotels/${hid}/meta`), enabled: !!hid });
  const view = params.view ?? (loc.pathname.slice(1) || "today");

  useEffect(() => {
    if (routeHid) remember(routeHid);
  }, [routeHid]);

  if (!user) return <Navigate to="/login" replace />;
  if (hotels.isPending) return <div className="auth-wrap loading">Loading…</div>;
  if (routeHid && !list.some((h) => h.id === routeHid)) return <Navigate to="/" replace />;
  if (loc.pathname === "/") {
    if (!hid) return <Navigate to="/portfolio" replace />;
    return <Navigate to={`/h/${hid}/today`} replace />;
  }

  const go = (to: string) => {
    nav(to);
    window.scrollTo(0, 0);
  };
  const switchHotel = (id: number) => {
    remember(id);
    const v = HOTEL_VIEWS.some((x) => x.id === view) || view === "settings" ? view : "today";
    go(`/h/${id}/${v}`);
    toast(`Switched to ${list.find((h) => h.id === id)?.name}`);
  };

  const m = meta.data;
  const badges: Record<string, number> = m ? { settings: m.gaps.length } : {};
  const items: { id: string; label: string; g: string; to: string }[] = [
    ...(user.can.all_hotels || list.length > 1 ? [{ id: "portfolio", label: "All hotels", g: "Portfolio", to: "/portfolio" }] : []),
    ...(hid ? HOTEL_VIEWS.map((v) => ({ ...v, to: `/h/${hid}/${v.id}` })) : []),
    ...(user.can.settings && hid ? [{ id: "settings", label: "Hotel settings", g: "Admin", to: `/h/${hid}/settings` }] : []),
    ...(user.can.team ? [{ id: "group-staah", label: "Connect STAAH", g: "Admin", to: "/staah" }, { id: "team", label: "Team & access", g: "Admin", to: "/team" }] : []),
  ];
  let last = "";

  const inHotel = !!routeHid;
  return (
    <div className="app">
      <aside className="rail">
        <div className="brand">
          <div className="mark">R</div>
          <div>
            <b>Revenue Desk</b>
            <small>{user.org.name}</small>
          </div>
        </div>
        {list.length > 0 && (
          <label className="switch">
            <span>Property</span>
            <select aria-label="Choose hotel" value={hid ?? ""} onChange={(e) => switchHotel(Number(e.target.value))}>
              {list.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.name} · {h.city.split(",").pop()?.trim()}
                </option>
              ))}
            </select>
          </label>
        )}
        <nav className="nav" aria-label="Sections">
          {items.map((v) => {
            const tag = v.g !== last ? <div className="tag">{v.g}</div> : null;
            last = v.g;
            const b = badges[v.id] ?? 0;
            return (
              <span key={v.id} style={{ display: "contents" }}>
                {tag}
                <button aria-current={v.id === view} onClick={() => go(v.to)}>
                  {v.label}
                  {b ? <span className="count">{b}</span> : null}
                </button>
              </span>
            );
          })}
        </nav>
        {m && (
          <div className="hotel">
            <b>{m.name}</b>
            {m.city}{m.rooms ? ` · ${m.rooms} rooms` : ""}{m.kind ? ` · ${m.kind}` : ""}
            <br />
            {m.freshness.connected
              ? `STAAH ${m.freshness.status === "ok" ? "synced" : m.freshness.status}${m.freshness.bookings_at ? " · " + ago(m.freshness.bookings_at) : ""}`
              : "STAAH not connected"}
          </div>
        )}
        <div className="user">
          <span>
            <b>{user.name}</b> · {user.role_label}
          </span>
          <span>{user.email}</span>
          <div className="row">
            <button className="btn small" onClick={logout}>
              Sign out
            </button>
          </div>
        </div>
      </aside>
      <main>
        {inHotel ? (
          m ? (
            <HotelProvider hid={m.id} meta={m}>
              <Outlet />
              <DrawerHost />
            </HotelProvider>
          ) : (
            <div className="loading">Loading…</div>
          )
        ) : (
          <Outlet />
        )}
      </main>
    </div>
  );
}

function DrawerHost() {
  const { day, close } = useDayDrawer();
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && day && close();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [day, close]);
  return day ? <DayDrawer k={day} onClose={close} /> : null;
}
