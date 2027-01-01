/** Sorting the song library by what is new, sung lately, sung most, or due for a comeback. */
import { daysUntil, fmtDate } from "@/utils/musicFormat";

export const SONG_SORTS = [
  { id: "title", label: "A–Z" },
  { id: "new", label: "Newest" },
  { id: "recent", label: "Recently sung" },
  { id: "most", label: "Most sung" },
  { id: "rest", label: "Not sung lately" },
];

const NONE = { added: "", times: 0, last: null, next: null };
const byTitle = (a, b) => a.title.localeCompare(b.title);
const long = (iso) => fmtDate(iso, { month: "long", year: "numeric" });
const short = (iso) => fmtDate(iso, iso.slice(0, 4) === String(new Date().getFullYear()) ? { month: "short", day: "numeric" } : { month: "short", day: "numeric", year: "numeric" });

/** How long ago it was last sung, in groups a leader can plan with. */
function restGroup(last) {
  const days = -daysUntil(last);
  if (days <= 28) return "Sung in the last 4 weeks";
  if (days <= 91) return "1 to 3 months ago";
  if (days <= 182) return "3 to 6 months ago";
  return "More than 6 months ago";
}

/** Songs in order, in labelled groups: [{ label, songs }]. */
export function groupSongs(songs, plays, sort) {
  const p = (s) => plays[s.name] || NONE;
  const newestFirst = (k) => (a, b) => (p(b)[k] || "").localeCompare(p(a)[k] || "") || byTitle(a, b);
  const [order, label] = {
    title: [byTitle, (s) => (/^[a-z]/i.test(s.title) ? s.title[0].toUpperCase() : "#")],
    new: [newestFirst("added"), (s) => (p(s).added ? `Added ${long(p(s).added)}` : "Added")],
    recent: [newestFirst("last"), (s) => (p(s).last ? fmtDate(p(s).last, { weekday: "short", month: "short", day: "numeric", year: "numeric" }) : "Not sung yet")],
    most: [(a, b) => p(b).times - p(a).times || newestFirst("last")(a, b), (s) => (p(s).times ? `Sung ${times(p(s).times)}` : "Not sung yet")],
    rest: [(a, b) => (p(a).last || "").localeCompare(p(b).last || "") || byTitle(a, b), (s) => (p(s).last ? restGroup(p(s).last) : "Not sung yet")],
  }[sort];
  const out = [];
  for (const s of [...songs].sort(order)) {
    const l = label(s);
    if (out[out.length - 1]?.label !== l) out.push({ label: l, songs: [] });
    out[out.length - 1].songs.push(s);
  }
  return out;
}

const times = (n) => (n === 1 ? "once" : n === 2 ? "twice" : `${n} times`);

/** "Sung twice, last Jan 3 · planned Jan 17", or "" when nothing is known. */
export function playedText(play) {
  if (!play) return "";
  const out = [play.times ? `Sung ${times(play.times)}, last ${short(play.last)}` : "Not sung yet"];
  if (play.next) out.push(`planned ${short(play.next)}`);
  return out.join(" · ");
}
