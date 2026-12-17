/**
 * Song arrangement from the arrangement-note pills (Song.notes, one per line).
 *
 * Each pill may name a section of the chart ("Stanza 1 (less beat)",
 * "Chorus x2", "Ending · Chorus · lines 3–4"). The longest section label found
 * in the pill wins. A line spec narrows it to part of the section:
 *   "lines 3-4", "line 2", "lines 1, 3-4", "last 2 lines", "first line".
 * Pills naming no section ("Instrumental", "Slow ending") are cues.
 */

/** Sections of a chart in order: [{ label, lines: [raw ChordPro lines] }]. */
export function chartSections(chart) {
  const out = [];
  let cur = null;
  for (const raw of (chart || "").replace(/\r/g, "").split("\n")) {
    const m = /^\s*\{\s*(?:c|comment|ci|cb|comment_italic|comment_box)\s*:\s*(.*?)\s*\}\s*$/i.exec(raw);
    if (m) {
      cur = { label: m[1], lines: [] };
      out.push(cur);
    } else if (cur && raw.trim() && !/^\s*\{.*\}\s*$/.test(raw)) {
      cur.lines.push(raw);
    }
  }
  return out;
}

const NUM = String.raw`\d+\s*(?:-|–|to)\s*\d+|\d+`;
const LINES_RE = new RegExp(String.raw`(?:\s*[·:,-]\s*)?\blines?\s+((?:${NUM})(?:\s*,\s*(?:${NUM}))*)`, "i");
const LAST_RE = /(?:\s*[·:,-]\s*)?\blast\s+(?:(\d+)\s+)?lines?\b/i;
const FIRST_RE = /(?:\s*[·:,-]\s*)?\bfirst\s+(?:(\d+)\s+)?lines?\b/i;

function escapeRe(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

/**
 * Parse one pill against the song's section labels.
 * Returns { text, section, pick } where pick is null (whole section) or a
 * function (total lines) → sorted 1-based line numbers.
 */
export function parseNote(text, labels) {
  let section = null;
  for (const label of [...labels].sort((a, b) => b.length - a.length)) {
    if (new RegExp(String.raw`(^|[^\p{L}\d])${escapeRe(label)}($|[^\p{L}\d])`, "iu").test(text)) {
      section = label;
      break;
    }
  }
  let pick = null;
  let m;
  if ((m = LINES_RE.exec(text))) {
    const nums = [];
    for (const part of m[1].split(",")) {
      const r = /(\d+)\s*(?:-|–|to)\s*(\d+)/.exec(part);
      if (r) for (let n = +r[1]; n <= +r[2]; n++) nums.push(n);
      else nums.push(+part.trim());
    }
    pick = (total) => [...new Set(nums)].filter((n) => n >= 1 && n <= total).sort((a, b) => a - b);
  } else if ((m = LAST_RE.exec(text))) {
    const k = +(m[1] || 1);
    pick = (total) => Array.from({ length: Math.min(k, total) }, (_, i) => total - Math.min(k, total) + i + 1);
  } else if ((m = FIRST_RE.exec(text))) {
    const k = +(m[1] || 1);
    pick = (total) => Array.from({ length: Math.min(k, total) }, (_, i) => i + 1);
  }
  return { text, section, pick };
}

/** Pills (notes text) → blocks: [{ index, text, section, lines, numbers, total, partial }]. */
export function buildArrangement(chart, notes) {
  const sections = chartSections(chart);
  const labels = sections.map((s) => s.label);
  const pills = (notes || "").split("\n").map((l) => l.trim()).filter(Boolean);
  return pills.map((text, index) => {
    const n = parseNote(text, labels);
    const sec = n.section ? sections.find((s) => s.label === n.section) : null;
    if (!sec) return { index, text, section: null, lines: [], numbers: [], total: 0, partial: false };
    const total = sec.lines.length;
    const numbers = n.pick ? n.pick(total) : Array.from({ length: total }, (_, i) => i + 1);
    return {
      index,
      text,
      section: sec.label,
      lines: numbers.map((k) => sec.lines[k - 1]),
      numbers,
      total,
      partial: numbers.length !== total,
      allLines: sec.lines,
    };
  });
}

/** True when at least one pill points at a section (worth an arranged view). */
export function hasArrangement(chart, notes) {
  return buildArrangement(chart, notes).some((b) => b.section);
}

/** The arrangement as a chart: each pill becomes a labelled block. */
export function arrangementChart(chart, notes) {
  return buildArrangement(chart, notes)
    .map((b) => [`{c: ${b.text}}`, ...b.lines].join("\n"))
    .join("\n\n");
}

/** "1,2,3,5" → "1–3, 5". */
export function formatNumbers(nums) {
  const out = [];
  for (let i = 0; i < nums.length; i++) {
    let j = i;
    while (j + 1 < nums.length && nums[j + 1] === nums[j] + 1) j++;
    out.push(i === j ? `${nums[i]}` : `${nums[i]}–${nums[j]}`);
    i = j;
  }
  return out.join(", ");
}

/** Pill text without any line spec. */
export function stripLineSpec(text) {
  return text.replace(LINES_RE, "").replace(LAST_RE, "").replace(FIRST_RE, "").replace(/\s*[·:,-]\s*$/, "").trim();
}

/**
 * New pill text after choosing lines. `numbers` empty or all → whole section.
 * Adds the section name when the pill doesn't mention it (e.g. "Ending").
 */
export function withLines(text, section, numbers, total) {
  let base = stripLineSpec(text);
  if (section && !new RegExp(String.raw`(^|[^\p{L}\d])${escapeRe(section)}($|[^\p{L}\d])`, "iu").test(base)) {
    base = `${base} · ${section}`;
  }
  if (!numbers.length || numbers.length === total) return base;
  const spec = numbers.length === 1 ? `line ${numbers[0]}` : `lines ${formatNumbers(numbers)}`;
  return `${base} · ${spec}`;
}
