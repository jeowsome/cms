/** Date/time helpers for the music team pages (dates are ISO yyyy-mm-dd). */

export function parseISO(iso) {
  if (!iso) return null;
  const [d, t] = String(iso).split(/[ T]/);
  const [y, m, day] = d.split("-").map(Number);
  const out = new Date(y, m - 1, day);
  if (t) {
    const [hh, mm] = t.split(":").map(Number);
    out.setHours(hh || 0, mm || 0);
  }
  return out;
}

export function todayISO() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export function fmtTime(hms) {
  if (!hms) return "";
  const [h, m] = String(hms).split(":").map(Number);
  const ampm = h >= 12 ? "PM" : "AM";
  const hr = h % 12 || 12;
  return `${hr}:${String(m || 0).padStart(2, "0")} ${ampm}`;
}

export function fmtDate(iso, opts = { weekday: "short", month: "short", day: "numeric" }) {
  const d = parseISO(iso);
  return d ? d.toLocaleDateString("en-US", opts) : "";
}

export function fmtLongDate(iso) {
  return fmtDate(iso, { weekday: "long", month: "long", day: "numeric" });
}

export function fmtPractice(dt) {
  const d = parseISO(dt);
  if (!d) return "";
  return d.toLocaleString("en-US", { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

export function monthShort(iso) {
  return fmtDate(iso, { month: "short" }).toUpperCase();
}

export function dayNum(iso) {
  return parseISO(iso)?.getDate() ?? "";
}

export function weekdayShort(iso) {
  return fmtDate(iso, { weekday: "short" });
}

/** Whole days from today until `iso` (0 = today). */
export function daysUntil(iso) {
  const d = parseISO(iso);
  if (!d) return null;
  const t = parseISO(todayISO());
  return Math.round((d - t) / 864e5);
}

export function relDays(iso) {
  const n = daysUntil(iso);
  if (n === null) return "";
  if (n === 0) return "Today";
  if (n === 1) return "Tomorrow";
  if (n === -1) return "Yesterday";
  if (n < 0) return `${-n} days ago`;
  if (n < 7) return `In ${n} days`;
  const w = Math.round(n / 7);
  return `In ${w} week${w > 1 ? "s" : ""}`;
}

export function timeAgo(dt) {
  const d = parseISO(dt);
  if (!d) return "";
  const mins = Math.round((Date.now() - d.getTime()) / 6e4);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const h = Math.round(mins / 60);
  if (h < 24) return `${h}h ago`;
  const days = Math.round(h / 24);
  return days < 30 ? `${days}d ago` : fmtDate(dt, { month: "short", day: "numeric" });
}

/** "Since Mar 2024 · 2y 9m" */
export function tenure(iso) {
  const d = parseISO(iso);
  if (!d) return { since: "—", length: "" };
  const now = new Date();
  let months = (now.getFullYear() - d.getFullYear()) * 12 + (now.getMonth() - d.getMonth());
  if (months < 0) months = 0;
  const y = Math.floor(months / 12);
  const m = months % 12;
  const length = y ? `${y}y${m ? ` ${m}m` : ""}` : m ? `${m} month${m > 1 ? "s" : ""}` : "New";
  return { since: d.toLocaleDateString("en-US", { month: "short", year: "numeric" }), length };
}

export const MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export function shiftMonth(month, year, delta) {
  let i = MONTHS.indexOf(month) + delta;
  let y = year;
  while (i < 0) { i += 12; y -= 1; }
  while (i > 11) { i -= 12; y += 1; }
  return { month: MONTHS[i], year: y };
}

export const KIND_LABELS = { vacation: "Away", medical: "Medical", event: "Event", suspended: "On break" };

/** The first whole symbol of `s`: an emoji made of several code points stays in one piece. */
function firstSymbol(s) {
  if (typeof Intl !== "undefined" && Intl.Segmenter) {
    for (const g of new Intl.Segmenter().segment(s)) return g.segment;
  }
  return Array.from(s)[0] || "";
}

/** "Ana Cruz 🎸" → "AC". Emojis are left out, unless the name is only emojis. */
export function initials(name) {
  const n = (name || "").trim();
  const letters = n.split(/\s+/).map((w) => w.match(/[\p{L}\p{N}]/u)?.[0]).filter(Boolean);
  return letters.slice(0, 2).join("").toUpperCase() || firstSymbol(n) || "?";
}

/** First name for tight spots, with the emojis next to it: "🎸 Ben Cruz" → "🎸 Ben". */
export function firstNameOf(name) {
  const words = (name || "").trim().split(/\s+/);
  const first = words.findIndex((w) => /[\p{L}\p{N}]/u.test(w));
  if (first < 0) return words.join(" ");
  let end = first + 1;
  while (end < words.length && !/[\p{L}\p{N}]/u.test(words[end])) end += 1;
  return words.slice(0, end).join(" ");
}

/** A member's roles in one service: "Back Up Singer 2, Laptop". */
export const rolesText = (s) => [s.role_label || s.role, ...(s.extras || []).map((x) => x.role)].join(", ");
