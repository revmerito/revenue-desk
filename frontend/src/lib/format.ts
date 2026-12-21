export const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
export const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const parseK = (k: string) => {
  const [y, m, d] = k.split("-").map(Number);
  return new Date(y, m - 1, d);
};
export const fmtD = (k: string) => {
  const d = parseK(k);
  return `${DOW[d.getDay()]} ${d.getDate()} ${MON[d.getMonth()]}`;
};
export const fmtLong = (k: string) => {
  const d = parseK(k);
  return `${DOW[d.getDay()]} ${d.getDate()} ${MON[d.getMonth()]} ${d.getFullYear()}`;
};
export const inr = (n: number) => (n < 0 ? "−" : "") + "₹" + Math.abs(Math.round(n)).toLocaleString("en-IN");
export const lakh = (n: number) => (n < 0 ? "−" : "") + "₹" + (Math.abs(n) / 1e5).toFixed(1) + "L";
export const pct = (n: number) => Math.round(n * 100) + "%";
export const sgn = (n: number) => (n > 0 ? "+" : "");

export function ago(iso: string) {
  const m = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (m < 60) return `${m} min ago`;
  if (m < 60 * 24) return `${Math.round(m / 60)} hr ago`;
  if (m < 60 * 48) return "Yesterday";
  return `${Math.round(m / 1440)} days ago`;
}

/** Nullable versions: a dash when the number is not known yet. */
export const inrN = (n: number | null | undefined) => (n == null ? "—" : inr(n));
export const pctN = (n: number | null | undefined) => (n == null ? "—" : pct(n));
