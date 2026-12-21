export interface Perms {
  price: boolean;
  reviews: boolean;
  settings: boolean;
  team: boolean;
  all_hotels: boolean;
}
export interface User {
  id: number;
  name: string;
  email: string;
  role: string;
  role_label: string;
  hotel_ids: number[];
  is_active: boolean;
  org: { id: number; name: string };
  can: Perms;
}
export interface Session {
  token: string;
  user: User;
}
export interface Hotel {
  id: number;
  name: string;
  city: string;
  kind: string;
  timezone: string;
  currency: string;
  floor: number | null;
  ceiling: number | null;
  staah_max_id: string | null;
  staah_property_id: string | null;
  staah_propid: string | null;
  rooms: number | null;
}
export interface Freshness {
  connected: boolean;
  mode: "web" | "partner" | null;
  status: "new" | "ok" | "error" | "expired" | "not_connected";
  error: string | null;
  ari_at: string | null;
  bookings_at: string | null;
  history_from: string | null;
}
export interface Gap {
  key: string;
  text: string;
  to: string;
}
export interface Meta extends Hotel {
  today: string;
  freshness: Freshness;
  gaps: Gap[];
  roomtypes: { name: string; count: number | null }[];
}
export interface Day {
  k: string;
  label: string;
  past: boolean;
  events: string[];
  otb: number;
  revenue: number;
  adr: number | null;
  occ: number | null;
  stly: number | null;
  p1: number;
  p7: number;
  bar: number | null;
  avail: number | null;
  tags: string[];
  ari_synced_at: string | null;
}
export interface Action {
  sev: "bad" | "warn" | "info";
  title: string;
  sub: string;
  cta: [string, string];
}
export interface Period {
  rooms: number;
  revenue: number;
  occ: number | null;
  adr: number | null;
  revpar: number | null;
  days: number;
}
export interface TodayData {
  month: string;
  cap: number | null;
  freshness: Freshness;
  mtd: Period | null;
  stly: Period | null;
  budget: { occ: number | null; adr: number | null } | null;
  pickup1: number;
  pickup7: number;
  actions: Action[];
  next14: Day[];
  next_month: { label: string; otb: number; revenue: number; stly: number | null };
  has_bookings: boolean;
}
export interface CalendarData {
  months: { y: number; m: number; label: string; otb: number }[];
  days: Day[];
  cap: number | null;
  freshness: Freshness;
}
export interface DayDetail {
  day: Day;
  year: number;
  cap: number | null;
  floor: number | null;
  ceiling: number | null;
  roomtypes: { room: string; plan: string | null; package: boolean; rate: number | null; avail: number | null; total: number | null; sold: number | null; min_stay: number | null; cta: boolean; ctd: boolean; stop_sell: boolean }[];
  bookings: { channel: string; booked: string; lead: number; nights: number; rooms: number; rate: number | null; room: string | null; status: string }[];
}
export interface PaceMonth {
  label: string;
  otb: number;
  revenue: number;
  adr: number | null;
  occ: number | null;
  stly: number | null;
  stly_revenue: number | null;
  pace: number | null;
  budget_rn: number | null;
}
export interface PaceData {
  months: PaceMonth[];
  cap: number | null;
  chart: { labels: string[]; otb: number[]; stly: number[] | null; markers: number[] };
  pickup: { l: string; b: number; c: number }[];
  lead: { label: string; v: number }[];
  lead_n: number;
  los: { label: string; v: number }[];
  stly_note: string | null;
}
export interface ChannelRow {
  n: string;
  channel_db_id: number | null;
  bookings: number;
  cancel_rate: number | null;
  rn: number;
  share: number;
  revenue: number;
  adr: number | null;
  comm: number | null;
  gst: number | null;
  cost: number | null;
  net: number | null;
}
export interface ChannelsData {
  days: number;
  rows: ChannelRow[];
  gross: number;
  rn: number;
  cost_total: number | null;
  cost_share: number | null;
  gst_total: number | null;
  missing_commission: string[];
}
export interface PortfolioData {
  rows: { hotel: Hotel; summary: { cap: number | null; occ7: number | null; pickup1: number; mtd_revenue: number; mtd_occ: number | null; freshness: Freshness; gaps: number } }[];
}
export interface RoomSetting {
  id: number;
  staah_room_id: string;
  name: string;
  parent: string | null;
  count: number | null;
  active: boolean;
}
export interface ChannelSetting {
  id: number;
  staah_channel_id: string;
  name: string;
  enabled: boolean;
  commission_pct: number | null;
  gst_on_commission: boolean;
}
export interface BudgetRow {
  month: string;
  occ: number | null;
  adr: number | null;
}
export interface EventRow {
  id: number;
  name: string;
  date_from: string;
  date_to: string;
  impact: "low" | "med" | "high";
}
export interface SyncRunRow {
  id: number;
  kind: string;
  status: "running" | "ok" | "error";
  started_at: string;
  finished_at: string | null;
  calls: number;
  rows: number;
  message: string | null;
}
export interface GroupStaah {
  session: { mode: "web" | "partner"; status: string; last_error: string | null; saved_at: string; saved_by: string; has: string[]; expires_at: string | null } | null;
  hotels: { id: number; name: string; max_id: string | null; has_propid: boolean; connected: boolean }[];
}
export interface DiscoveredProperty {
  max_id: string;
  name: string;
  propid: string | null;
  existing_hotel_id: number | null;
}
export interface StaahStatus {
  max_id: string | null;
  property_id: string | null;
  running: boolean;
  connection: {
    mode: "web" | "partner";
    status: string;
    last_error: string | null;
    saved_at: string;
    saved_by: string;
    has: string[];
    last_setup_at: string | null;
    last_ari_at: string | null;
    last_bookings_at: string | null;
    history_from: string | null;
  } | null;
  runs: SyncRunRow[];
}

// ---- reports: structured documents
export type Cell =
  | string
  | number
  | null
  | { inr: number }
  | { lakh: number }
  | { pct: number }
  | { vp: [number, number] }
  | { vpt: [number, number] }
  | { delta: number; fmt?: "int" | "inr" }
  | { pill: string; tone: string }
  | { text: string; note: string };
export interface Row {
  cells: Cell[];
  total: boolean;
}
export type Block =
  | { kind: "table"; head: string[]; rows: Row[] }
  | { kind: "commentary"; text: string }
  | { kind: "note"; text: string }
  | { kind: "bullets"; items: string[] }
  | { kind: "kv"; items: { value: Cell; label: string }[] };
export interface Section {
  title: string;
  sub: string | null;
  blocks: Block[];
}
export interface ReportDoc {
  id: string;
  title: string;
  period: string;
  generated: string;
  sections: Section[];
}
