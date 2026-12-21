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
export interface RoomType {
  name: string;
  cap: number;
  diff: number;
}
export interface Hotel {
  id: number;
  name: string;
  city: string;
  kind: string;
  template: string;
  rooms: number;
  roomtypes: RoomType[];
  floor: number;
  ceil: number;
}
export interface Meta extends Hotel {
  score: number;
  badges: Record<string, number>;
  business_date: string;
  data_source: string;
}
export interface Day {
  k: string;
  i: number;
  label: string;
  events: string[];
  hi: boolean;
  demand: number;
  fc: number;
  otb: number;
  stly: number;
  p1: number;
  p7: number;
  cur: number;
  rec: number;
  rate: number;
  applied: boolean;
  flagged: boolean;
  gap: number;
  restr: string | null;
  restr_applied: boolean;
  median: number;
  min: number;
  max: number;
  actual_adr: number;
  parity_issue: boolean;
  impact: number;
}
export interface Action {
  sev: "bad" | "warn" | "info";
  title: string;
  sub: string;
  impact: number | null;
  cta: [string, string];
}
export interface TodayData {
  kpis: {
    month: string;
    mtd_occ: number;
    stly_occ: number;
    bud_occ: number;
    mtd_adr: number;
    stly_adr: number;
    bud_adr: number;
    mtd_revpar: number;
    stly_revpar: number;
    fc_rev: number;
    bud_rev: number;
    pickup1: number;
    pickup7: number;
  };
  actions: Action[];
  next14: Day[];
  next_month: { label: string; otb: number; stly: number };
}
export interface CalendarData {
  months: { y: number; m: number; label: string; otb: number }[];
  days: Day[];
  flagged30: number;
}
export interface DayDetail {
  day: Day;
  year: number;
  context: string;
  calc: { median: number; score_rank: number; score_rank_label: string; pos_adj: number; df: number; pace: number; pace_adj: number; floor: number; ceil: number; remaining: number };
  roomtypes: { name: string; cap: number; otb: number; left: number; bar: number }[];
  upgrade_note: string;
  compset: { name: string; rate: number; score: number; me: boolean }[];
  parity: { channel: string; rate: number; below: boolean }[] | null;
}
export interface MonthAgg {
  label: string;
  y: number;
  m: number;
  n_days: number;
  otb: number;
  stly: number;
  fc: number;
  bud_rn: number;
  bud_rev: number;
  fc_rev: number;
  shown: number;
  last_day: number;
  pace: number;
  fc_vs_bud: number;
}
export interface PaceData {
  months: MonthAgg[];
  chart: { labels: string[]; fc: number[]; stly: number[]; otb: number[]; markers: number[] };
  pickup: { l: string; b: number; c: number }[];
  lead: { label: string; v: number }[];
  lead_note: string;
}
export interface CompsetDay {
  k: string;
  label: string;
  short: string;
  demand_note: string;
  has_event: boolean;
  rate: number;
  rec: number;
  median: number;
  min: number;
  max: number;
  comp: number[];
  rank: number;
  parity: Record<string, number>;
}
export interface CompsetData {
  days: CompsetDay[];
  hotels: { name: string; score: number }[];
  my_score: number;
  channels: string[];
  roomtype: string;
  rank_note: string;
}
export interface ChannelRow {
  n: string;
  t: string;
  share: number;
  adr: number;
  comm: number;
  gst: number;
  cost: number;
  net: number;
  rn: number;
  claimable: boolean;
  low_fee: boolean;
}
export interface ChannelsData {
  rows: ChannelRow[];
  cost_total: number;
  cost_share: number;
  gst_total: number;
  low_share: number;
  low_names: string;
  ota_name: string;
  save: number;
  direct_gain: number;
}
export interface GroupInput {
  name: string;
  arr: string;
  nights: number;
  rooms: number;
  rate: number;
  fnb: number;
}
export interface GroupData {
  input: GroupInput;
  nights: { label: string; fc: number; avail: number; disp: number; rate: number; disp_rev: number; grp_rev: number }[];
  t_group: number;
  fnb_profit: number;
  t_disp: number;
  net: number;
  min_rate: number;
  verdict: { tone: "good" | "warn" | "bad"; title: string; text: string };
  options: { k: string; label: string }[];
  cap: number;
}
export interface LeakData {
  period: string;
  nights: number;
  total: number;
  revenue: number;
  parts: [string, number][];
  cards: { amt: number; title: string; text: string }[];
  worst: { label: string; event: string | null; type: "cheap" | "high"; story: string; rate: number; opt: number; loss: number }[];
  by_month: { labels: string[]; cheap: number[]; high: number[] };
}
export interface Review {
  id: number;
  src: string;
  stars: number;
  name: string;
  text: string;
  status: "auto" | "pending" | "posted";
  flag: string | null;
  reply: string;
  received_at: string;
  posted_by: string | null;
}
export interface ReputationData {
  reviews: Review[];
  pending: number;
  themes: [string, number, number][];
  theme_note: string;
  scores: { name: string; mine: boolean; g: number; mmt: number; bk: number; ag: number; resp: string; rt: string }[];
}
export interface OtaChannel {
  name: string;
  score: number;
  items: { id: number; label: string; done: boolean }[];
}
export interface PortfolioData {
  business_date: string;
  rows: { hotel: Hotel; summary: { leak: number; alerts: number; upside: number; occ7: number; reviews: number; parity: number; cap: number } }[];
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
