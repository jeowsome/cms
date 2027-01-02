// Envelope number as stored on Church Member: digits, optionally followed by "A"
// ("#80" -> "80", "0101 - a" -> "101A"). Keep in step with clean_envelope() in
// doctype/music_team_registration/music_team_registration.py.
export function cleanEnvelope(value) {
  const text = String(value ?? "").trim().toUpperCase();
  if (/^(MT|OLD)/.test(text)) return ""; // a music-team placeholder or a retired number, not an envelope in use
  const m = text.match(/0*([0-9]+)(?:[\s-]*(A)(?![A-Z]))?/);
  return m ? m[1] + (m[2] || "") : "";
}
