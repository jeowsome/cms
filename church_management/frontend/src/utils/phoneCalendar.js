/** Accepted music slots as calendar events: an .ics file for the phone's own
 * calendar app, or a prefilled Google Calendar link for one event. */

const APP_URL = "https://jbc-pasig.com/church_management#/music/me";
const CHURCH = "Jezreel Baptist Church, Bayabas Extension, NAPICO, Manggahan, Pasig City";
const ZONE = "Asia/Manila"; // UTC+8 all year, no daylight saving
const ZONE_HOURS = 8;
// How long each lasts, in minutes: 9:00-11:30 AM, 6:00-7:30 PM (Worship Service records).
const MINUTES = { Morning: 150, Evening: 90, practice: 90 };

/** "2027-01-03" + "09:00:00", Manila time, whatever zone the phone is in. */
function manila(date, time) {
  const [y, m, d] = date.split("-").map(Number);
  const [hh, mm] = time.split(":").map(Number);
  return new Date(Date.UTC(y, m - 1, d, (hh || 0) - ZONE_HOURS, mm || 0));
}
const plus = (d, minutes) => new Date(d.getTime() + minutes * 6e4);

const serviceId = (s) => `music-${s.date}-${s.service.toLowerCase()}`;
// The morning's practice keeps the id from when a Sunday had only one.
const practiceId = (s) => `music-practice-${s.date}${s.service === "Evening" ? "-evening" : ""}`;
const isPractice = (id) => id.startsWith("music-practice-");
/** The same Sunday's practice for the other service. */
const twinId = (id) => (id.endsWith("-evening") ? id.slice(0, -"-evening".length) : `${id}-evening`);
const rolesOf = (s) => [s.role_label || s.role, ...(s.extras || []).map((x) => x.role)].join(" + ");

/** Each service, plus its practice when one is set and still ahead. When morning
 * and evening practise together, that practice is listed once. */
export function calendarEvents(services) {
  const events = new Map();
  for (const s of services) {
    if (s.practice_datetime) {
      const [date, time = "00:00"] = s.practice_datetime.split(/[ T]/);
      const start = manila(date, time);
      const place = (s.practice_location || "").trim();
      const id = practiceId(s);
      if (start > new Date()) {
        events.set(id, {
          id,
          title: `Music team practice (${s.service.toLowerCase()})`,
          role: "",
          place: place || "Church",
          start,
          end: plus(start, MINUTES.practice),
          location: !place || place.toLowerCase() === "church" ? CHURCH : place,
          details: `Songs and lineup: ${APP_URL}`,
        });
      }
    }
    const start = manila(s.date, s.time);
    const roles = rolesOf(s);
    const id = serviceId(s);
    events.set(id, {
      id,
      title: `${s.service} worship: ${roles}`,
      role: roles,
      place: "Church",
      start,
      end: plus(start, MINUTES[s.service] || 90),
      location: CHURCH,
      details: `You're serving as ${roles}.\nSongs and lineup: ${APP_URL}`,
    });
  }
  for (const [id, e] of events) {
    const twin = isPractice(id) && !id.endsWith("-evening") && events.get(twinId(id));
    if (twin && +twin.start === +e.start && twin.place === e.place) {
      events.delete(twin.id);
      e.title = "Music team practice";
    }
  }
  return [...events.values()].sort((a, b) => a.start - b.start);
}

/** "Sat, Jan 2, 4:00 PM", in church time. */
export const fmtEventTime = (d) =>
  d.toLocaleString("en-US", { timeZone: ZONE, weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

const stamp = (d) => d.toISOString().replace(/[-:]|\.\d{3}/g, ""); // 20270103T010000Z
const escape = (s) => s.replace(/[\\;,]/g, "\\$&").replace(/\r?\n/g, "\\n");

/** Calendar files allow 75 bytes a line; longer ones continue after a space. */
function fold(line) {
  const size = (s) => new TextEncoder().encode(s).length;
  const out = [];
  let cur = "";
  for (const ch of line) {
    if (size(cur + ch) > 75) {
      out.push(cur);
      cur = " ";
    }
    cur += ch;
  }
  return [...out, cur].join("\r\n");
}

export function icsText(events, now = new Date()) {
  // The same id with a higher sequence lets a calendar update an event added before.
  const sequence = Math.floor(now.getTime() / 6e4);
  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Jezreel Baptist Church Pasig//Music Team//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    ...events.flatMap((e) => [
      "BEGIN:VEVENT",
      `UID:${e.id}@jbc-pasig.com`,
      `DTSTAMP:${stamp(now)}`,
      `SEQUENCE:${sequence}`,
      `DTSTART:${stamp(e.start)}`,
      `DTEND:${stamp(e.end)}`,
      `SUMMARY:${escape(e.title)}`,
      `LOCATION:${escape(e.location)}`,
      `DESCRIPTION:${escape(e.details)}`,
      "END:VEVENT",
    ]),
    "END:VCALENDAR",
    "",
  ].map(fold).join("\r\n");
}

/** Android only downloads calendar files, so there Google Calendar links come first.
 * With "desktop site" on (some tablets and foldables) it says Linux, but has touch. */
export function isAndroid(nav = navigator) {
  return /Android/i.test(nav.userAgent) || (/Linux/i.test(nav.userAgent) && nav.maxTouchPoints > 1);
}

export function downloadIcs(events) {
  const url = URL.createObjectURL(new Blob([icsText(events)], { type: "text/calendar;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "jbc-music-schedule.ics";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 6e4); // phones may still be reading it
}

export function googleCalendarUrl(e) {
  const q = new URLSearchParams({
    action: "TEMPLATE",
    text: e.title,
    dates: `${stamp(e.start)}/${stamp(e.end)}`,
    ctz: ZONE,
    location: e.location,
    details: e.details,
  });
  return `https://calendar.google.com/calendar/render?${q}`;
}

/* What the member already added. `saved` is {event id: {start, role, place}} from
 * api/music_calendar.py, or null when it couldn't be loaded. */

const isoUtc = (d) => d.toISOString().replace(/\.\d{3}/, ""); // 2027-01-03T01:00:00Z

/** Events in the form the server keeps. */
export const toSaved = (events) =>
  Object.fromEntries(events.map((e) => [e.id, { start: isoUtc(e.start), role: e.role, place: e.place }]));

/** What the member saved for this event. Someone serving both services may have
 * it under the other one's practice, when both are at the same time and place. */
export function savedEvent(e, saved) {
  if (saved?.[e.id] || !isPractice(e.id)) return saved?.[e.id];
  const twin = saved?.[twinId(e.id)];
  return twin?.start === isoUtc(e.start) && twin.place === e.place ? twin : undefined;
}

/** What to tell the member about one event, or "" when their calendar has it right. */
export function eventChange(e, saved) {
  const old = savedEvent(e, saved);
  const when = fmtEventTime(e.start);
  const practice = isPractice(e.id);
  if (!old) return practice ? `Practice, ${when}, isn't in your calendar yet` : "";
  const out = [];
  if (old.start !== isoUtc(e.start)) out.push(practice ? `Practice is now ${when}` : `The service is now ${when}`);
  if (old.place !== e.place) out.push(practice ? `Practice is now at ${e.place}` : `The service is now at ${e.place}`);
  if (old.role !== e.role) out.push(`Your role is now ${e.role}`);
  return out.join(". ");
}

/** A saved practice that has since been taken off the plan. */
export const droppedPractices = (services, saved) =>
  services.filter((s) => !s.practice_datetime && saved?.[practiceId(s)]).map(practiceId);

/** One card: { state: "new" | "added" | "changed", changes: [text] }. */
export function calendarState(s, saved) {
  if (!saved?.[serviceId(s)]) return { state: "new", changes: [] };
  const changes = calendarEvents([s]).map((e) => eventChange(e, saved)).filter(Boolean);
  for (const id of droppedPractices([s], saved)) {
    changes.push(`Practice on ${fmtEventTime(new Date(saved[id].start))} was called off. Delete it from your calendar`);
  }
  return { state: changes.length ? "changed" : "added", changes };
}

/** Added events whose slot is no longer the member's: [{ id, label }]. */
export function leftoverEvents(services, saved) {
  const mine = new Set(services.flatMap((s) => [serviceId(s), practiceId(s)]));
  // Still needed when the other service's practice is that same one.
  for (const e of calendarEvents(services)) {
    if (savedEvent(e, saved) && !saved[e.id]) mine.add(twinId(e.id));
  }
  return Object.entries(saved || {})
    .filter(([id, e]) => !mine.has(id) && new Date(e.start) > new Date())
    .map(([id, e]) => {
      const what = isPractice(id) ? "Practice" : id.endsWith("morning") ? "Morning worship" : "Evening worship";
      return { id, label: `${what} · ${fmtEventTime(new Date(e.start))}` };
    });
}
