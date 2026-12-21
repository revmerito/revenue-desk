import { Navigate, Route, Routes, useParams } from "react-router-dom";
import { useAuth } from "./lib/auth";
import Shell from "./components/Shell";
import { Login, Signup } from "./pages/Auth";
import Portfolio from "./pages/Portfolio";
import Today from "./pages/Today";
import Calendar from "./pages/Calendar";
import { Channels, Compset, Group, Leak, Pace } from "./pages/Revenue";
import Reports from "./pages/Reports";
import { Content, Reputation } from "./pages/Guests";
import Roadmap from "./pages/Roadmap";
import { Settings, Team } from "./pages/Admin";

const VIEWS: Record<string, () => JSX.Element> = {
  today: Today,
  leak: Leak,
  calendar: Calendar,
  pace: Pace,
  compset: Compset,
  channels: Channels,
  group: Group,
  reports: Reports,
  reputation: Reputation,
  content: Content,
  settings: Settings,
};

function HotelView() {
  const { hid, view } = useParams();
  const V = VIEWS[view ?? ""];
  return V ? <V key={`${hid}-${view}`} /> : <Navigate to={`/h/${hid}/today`} replace />;
}

export default function App() {
  const { ready } = useAuth();
  if (!ready) return <div className="auth-wrap loading">Loading…</div>;
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route element={<Shell />}>
        <Route path="/" element={null} />
        <Route path="/portfolio" element={<Portfolio />} />
        <Route path="/roadmap" element={<Roadmap />} />
        <Route path="/team" element={<Team />} />
        <Route path="/h/:hid/:view" element={<HotelView />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
