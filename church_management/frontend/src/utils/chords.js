/**
 * Chord chart helpers: parse the ChordPro subset stored on Song.chart,
 * transpose, and derive per-instrument views (keyboard / guitar capo / bass).
 * The server-side twin (PDF + chords-above-lyrics conversion) lives in
 * church_management/chordpro.py.
 */

const SHARPS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const FLATS = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"];
const LETTER = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };

// Keys conventionally written with flats (major and relative minor).
const FLAT_KEYS = new Set(["F", "Bb", "Eb", "Ab", "Db", "Gb", "Dm", "Gm", "Cm", "Fm", "Bbm", "Ebm"]);

/** Keys offered in the key picker, in circle-friendly order. */
export const MAJOR_KEYS = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"];
export const MINOR_KEYS = ["Am", "Bbm", "Bm", "Cm", "C#m", "Dm", "D#m", "Em", "Fm", "F#m", "Gm", "G#m"];

// The quality stops at separators, so "C-D-Em" or "C - G" is a run, not one chord.
const CHORD_RE = /^([A-G])([#b♯♭]?)([^/\s\-–—,|()]*)(?:\/([A-G])([#b♯♭]?))?$/;

export function noteIndex(letter, accidental = "") {
  if (!(letter in LETTER)) return null;
  let i = LETTER[letter];
  if (accidental === "#" || accidental === "♯") i += 1;
  if (accidental === "b" || accidental === "♭") i -= 1;
  return (i + 12) % 12;
}

function noteName(index, flats) {
  return (flats ? FLATS : SHARPS)[((index % 12) + 12) % 12];
}

export function parseChord(chord) {
  const m = CHORD_RE.exec((chord || "").trim());
  if (!m) return null;
  return {
    root: noteIndex(m[1], m[2]),
    quality: m[3] || "",
    bass: m[4] ? noteIndex(m[4], m[5]) : null,
  };
}

/** Parse a key like "G", "Bb", "F#m" → { index, minor } or null. */
export function parseKey(key) {
  const m = /^([A-G])([#b]?)(m?)$/.exec((key || "").trim());
  if (!m) return null;
  return { index: noteIndex(m[1], m[2]), minor: m[3] === "m" };
}

export function keyName(index, minor, preferFlats = null) {
  const sharpName = noteName(index, false) + (minor ? "m" : "");
  const flatName = noteName(index, true) + (minor ? "m" : "");
  if (preferFlats === true) return flatName;
  if (preferFlats === false) return sharpName;
  // Pick the conventional spelling: Bb not A#, but F# rather than Gb.
  if (FLAT_KEYS.has(flatName)) return flatName;
  if (sharpName === "C#" || sharpName === "G#" || sharpName === "D#" || sharpName === "A#") return flatName;
  return sharpName;
}

export function transposeKey(key, semitones) {
  const k = parseKey(key);
  if (!k) return key || "";
  return keyName(k.index + semitones, k.minor);
}

/** Semitones to move from one key to another (−5…+6, the shorter way). */
export function semitonesBetween(fromKey, toKey) {
  const a = parseKey(fromKey);
  const b = parseKey(toKey);
  if (!a || !b) return 0;
  let d = (b.index - a.index + 12) % 12;
  if (d > 6) d -= 12;
  return d;
}

export function keyPrefersFlats(key) {
  const k = parseKey(key);
  if (!k) return false;
  return FLAT_KEYS.has(keyName(k.index, k.minor));
}

// Separators inside one chord slot: runs like "C-D-Em", "(G)", "G | D", "C, G".
const RUN_SPLIT = /(\s+|[-–—,|]+|[()])/;

/**
 * Apply `fn` to every chord in a chord slot. A plain chord ("D/F#") is one
 * chord; a run ("C-D-Em", "(G)") is split on its separators, and anything
 * that isn't a chord ("x2", "N.C.") is kept as written.
 */
function mapChordSlot(slot, fn) {
  const single = parseChord(slot);
  if (single) return fn(single);
  return (slot || "")
    .split(RUN_SPLIT)
    .map((part) => {
      const c = part && !RUN_SPLIT.test(part) ? parseChord(part) : null;
      return c ? fn(c) : part;
    })
    .join("");
}

export function transposeChord(chord, semitones, flats) {
  return mapChordSlot(chord, (c) => {
    let out = noteName(c.root + semitones, flats) + c.quality;
    if (c.bass !== null) out += "/" + noteName(c.bass + semitones, flats);
    return out;
  });
}

/** The note a bass player plays: the slash bass, else the root. */
export function bassNote(chord, semitones = 0, flats = false) {
  return mapChordSlot(chord, (c) => noteName((c.bass ?? c.root) + semitones, flats));
}

/** The chords in one slot: "C-D-Em" → ["C", "D", "Em"], "D/F#" → ["D/F#"]. */
export function slotChords(slot) {
  if (parseChord(slot)) return [slot.trim()];
  return (slot || "").split(RUN_SPLIT).map((p) => p.trim()).filter((p) => p && parseChord(p));
}

const OPEN_SHAPES = ["C", "G", "D", "A", "E", "Am", "Em", "Dm"];

/** Smallest capo (0–7) that lets a guitarist play `key` with open shapes. */
export function suggestCapo(key) {
  const k = parseKey(key);
  if (!k) return 0;
  for (let capo = 0; capo <= 7; capo++) {
    if (OPEN_SHAPES.includes(keyName(k.index - capo, k.minor, false))) return capo;
  }
  return 0;
}

/** Diatonic chords of a key (for the editor's chord palette). */
export function diatonicChords(key) {
  const k = parseKey(key);
  if (!k) return [];
  const flats = keyPrefersFlats(key);
  const steps = k.minor
    ? [[0, "m"], [2, "dim"], [3, ""], [5, "m"], [7, "m"], [8, ""], [10, ""], [7, ""]]
    : [[0, ""], [2, "m"], [4, "m"], [5, ""], [7, ""], [9, "m"], [7, "7"], [11, "dim"]];
  return steps.map(([s, q]) => noteName(k.index + s, flats) + q);
}

/** First chord of a chart — used as the key when a song has none. */
export function firstChord(chart) {
  const re = /\[([^\]\n]+)\]/g;
  let m;
  while ((m = re.exec(chart || ""))) {
    const first = slotChords(m[1])[0];
    const c = first && parseChord(first);
    if (c) return noteName(c.root, false) + (/^m(?!aj)/.test(c.quality) ? "m" : "");
  }
  return "";
}

/**
 * Parse a chart into lines:
 *   { type: "section", text }
 *   { type: "empty" }
 *   { type: "line", segments: [{ chord, text }], hasChords, chordsOnly }
 */
export function parseChart(chart) {
  const out = [];
  for (const raw of (chart || "").replace(/\r/g, "").split("\n")) {
    const line = raw.replace(/\s+$/, "");
    const directive = /^\s*\{\s*([a-z_]+)\s*(?::\s*(.*?))?\s*\}\s*$/i.exec(line);
    if (directive) {
      const name = directive[1].toLowerCase();
      const value = directive[2] || "";
      if (["c", "comment", "ci", "comment_italic", "cb", "comment_box"].includes(name)) out.push({ type: "section", text: value });
      else if (["soc", "start_of_chorus"].includes(name)) out.push({ type: "section", text: value || "Chorus" });
      else if (["sov", "start_of_verse"].includes(name)) out.push({ type: "section", text: value || "Verse" });
      else if (["sob", "start_of_bridge"].includes(name)) out.push({ type: "section", text: value || "Bridge" });
      continue; // title, key, end_of_* etc. carry no display text here
    }
    if (!line.trim()) {
      if (out.length && out[out.length - 1].type !== "empty") out.push({ type: "empty" });
      continue;
    }
    const segments = [];
    const re = /\[([^\]\n]*)\]/g;
    let last = 0;
    let pending = null;
    let m;
    while ((m = re.exec(line))) {
      const text = line.slice(last, m.index);
      if (text || pending !== null) segments.push({ chord: pending, text });
      pending = m[1];
      last = re.lastIndex;
    }
    segments.push({ chord: pending, text: line.slice(last) });
    const hasChords = segments.some((s) => s.chord);
    const lyricText = segments.map((s) => s.text).join("").replace(/\(?\d*x\d*\)?|[\s|/\-–—.:]/gi, "");
    const chordsOnly = hasChords && !lyricText;
    out.push({ type: "line", segments, hasChords, chordsOnly });
  }
  while (out.length && out[out.length - 1].type === "empty") out.pop();
  return out;
}

/**
 * Split a line's segments into words so wrapping happens between words, with
 * each chord kept over the syllable it was placed on. Returns
 * [[{ chord, text }]] — a list of words, each a list of pieces.
 */
export function lineWords(segments) {
  const words = [];
  let cur = [];
  for (const seg of segments) {
    const parts = seg.text.match(/\S*\s*/g).filter(Boolean);
    if (!parts.length) parts.push("");
    parts.forEach((text, i) => {
      if (cur.length && /\s$/.test(cur[cur.length - 1].text)) {
        words.push(cur);
        cur = [];
      }
      cur.push({ chord: i === 0 ? seg.chord : null, text });
    });
  }
  if (cur.length) words.push(cur);
  return words;
}

/** Plain lyrics of a chart (no chords, no section labels). */
export function lyricsOnly(chart) {
  return (chart || "")
    .replace(/^\s*\{[^}]*\}\s*$/gm, "")
    .replace(/\[[^\]\n]*\]/g, "")
    .replace(/[ \t]+$/gm, "");
}

// --- Editing model (tap-to-place chord editor) -------------------------------

/**
 * Split a chart into editable rows. Lyric rows become plain text plus chords
 * at character positions: "[G]Amazing [C]grace" → text "Amazing grace",
 * chords [{pos:0,chord:"G"},{pos:8,chord:"C"}]. Directives and blank lines are
 * kept verbatim so a round trip never changes them.
 */
export function chartToRows(chart) {
  return (chart || "").replace(/\r/g, "").split("\n").map((raw) => {
    if (!raw.trim()) return { type: "blank", raw: "" };
    if (/^\s*\{[^}]*\}\s*$/.test(raw)) {
      const m = /^\s*\{\s*([a-z_]+)\s*(?::\s*(.*?))?\s*\}\s*$/i.exec(raw);
      return { type: "directive", raw, label: m?.[2] || m?.[1] || raw };
    }
    let text = "";
    const chords = [];
    const re = /\[([^\]\n]*)\]/g;
    let last = 0;
    let m;
    while ((m = re.exec(raw))) {
      text += raw.slice(last, m.index);
      if (m[1].trim()) chords.push({ pos: text.length, chord: m[1].trim() });
      last = re.lastIndex;
    }
    text += raw.slice(last);
    // Trailing spaces only position chords; rowsToChart pads them back.
    return { type: "line", text: text.replace(/\s+$/, ""), chords };
  });
}

/** Inverse of chartToRows. Chords past the end of the text pad it with spaces. */
export function rowsToChart(rows) {
  return rows
    .map((row) => {
      if (row.type !== "line") return row.raw;
      const chords = [...row.chords].sort((a, b) => a.pos - b.pos);
      let text = row.text;
      const end = chords.length ? chords[chords.length - 1].pos : 0;
      if (text.length < end) text = text.padEnd(end, " ");
      let out = "";
      let cursor = 0;
      for (const c of chords) {
        out += text.slice(cursor, c.pos) + `[${c.chord}]`;
        cursor = c.pos;
      }
      return (out + text.slice(cursor)).replace(/\s+$/, "");
    })
    .join("\n");
}

/** Every distinct chord used in a chart, in order of first use. */
export function chordsInChart(chart) {
  const seen = [];
  for (const m of (chart || "").matchAll(/\[([^\]\n]+)\]/g)) {
    for (const c of slotChords(m[1])) if (!seen.includes(c)) seen.push(c);
  }
  return seen;
}
