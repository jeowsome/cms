/** A service's songs and lineup as plain text, to paste or share in a chat. */
import { fmtDate } from "@/utils/musicFormat";

// "Worship Lead" is the slot; in a message it reads as the person's title.
const roleText = (label) => label.replace(/^Worship Lead\b(?!er)/, "Worship Leader");

/** `lineup` is the slots in the order to list them. */
export function lineupText(svc, lineup = svc.lineup) {
  const songs = [
    ...(svc.setlist?.items || []).map((i) => i.title),
    ...(svc.songs_text || "").split("\n").map((s) => s.trim()).filter(Boolean),
  ];
  return [
    `${fmtDate(svc.date, { month: "long", day: "numeric", year: "numeric" })} - ${svc.service} worship service`,
    ...(svc.led_by ? [`Led by ${svc.led_by}`] : []),
    ...songs.map((title, i) => `Song ${i + 1}: ${title}`),
    ...lineup.map((l) => `${roleText(l.label || l.role)}: ${l.member ? l.member_name : l.guest || "(open)"}`),
  ].join("\n");
}
