"""Chord chart helpers for the Song library.

Charts are stored in a small ChordPro subset:

  {c: Chorus}            section label
  [G]Amazing [C]grace    chords inline, placed before the syllable they fall on
  (blank line)           paragraph break

Song sheets usually come as "chords above lyrics": a line of chord symbols
spaced so each sits over its syllable, then the lyric line. `to_chordpro`
turns that layout (typed, pasted, or extracted from a text PDF) into inline
chords. Text that is already ChordPro passes through unchanged.
"""
import re

# Root, optional accidental, any run of quality/extension marks, optional bass.
_CHORD_RE = re.compile(
	r"^[A-G](?:#|b|♯|♭)?"
	r"(?:maj|min|dim|aug|sus|add|omit|no|m|M|\+|°|ø|Δ|\d|\(|\)|#|b|♯|♭|-|,|\.)*"
	r"(?:/[A-G](?:#|b|♯|♭)?)?$"
)
# Tokens that may sit on a chord line without being chords.
_FILLER_RE = re.compile(
	r"^(?:\||\|\||/|-|–|—|\.+|\*|:|%|N\.?C\.?|\(?\d?x\d+\)?|\(?\d+x\)?|\(|\))$", re.I
)
_SECTION_WORDS = (
	"verse|chorus|koro|refrain|bridge|pre-?chorus|pre chorus|intro|outro|ending|coda|"
	"tag|interlude|instrumental|stanza|saknong|tulay|hook|vamp|turnaround|ad[- ]?lib|"
	"final chorus|last chorus|post-?chorus|ch|v(?=\\s*\\d)"
)
# One label: optional "Higher/Final/…" prefix, a section word, optional number.
_ONE_SECTION = rf"(?:(?:higher|lower|last|final|repeat)\s+)?(?:{_SECTION_WORDS})(?:\s*\d+|\s+[ivx]+)?"
_SECTION_RE = re.compile(
	rf"^[\[\(]?\s*{_ONE_SECTION}(?:\s*/\s*{_ONE_SECTION})*\s*"  # "Bridge/Outro"
	rf"(?:\((?:repeat|x?\d*x?|\d+x)\)|\(?x\d+\)?)?\s*[\]\)]?\s*:?\s*$",  # "(Repeat)", "x2"
	re.I,
)
# "Transition to Worthy, You Are Worthy" — a medley hand-off label.
_TRANSITION_RE = re.compile(r"^\s*transition\b.{0,60}$", re.I)
# "Intro: G C D", "Chorus: (x2)" — a label followed by chords on one line.
_LABELLED_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 \-']{0,24}?)\s*[:\-–]\s+(.*\S)\s*$")
_KEY_RE = re.compile(r"^\s*\(?\s*key\s*(?:of|:|-|=)?\s*([A-G](?:#|b)?m?)\s*\)?\s*$", re.I)
_KEY_INLINE_RE = re.compile(r"\bkey\s*(?:of|:|-|=)\s*([A-G](?:#|b)?m?)\b", re.I)
_META_RE = re.compile(r"^\s*(?:©|\(c\)|ccli|copyright|words\s+(?:and|&)\s+music|tempo|bpm|capo|time\s*:)", re.I)
_PAGE_NO_RE = re.compile(r"^\s*(?:page\s*)?\d{1,3}(?:\s*(?:of|/)\s*\d{1,3})?\s*$", re.I)


def is_chord(token):
	token = token.strip()
	if token.startswith("(") and token.endswith(")") and len(token) > 2:
		token = token[1:-1]
	return bool(token) and bool(_CHORD_RE.match(token))


def is_chord_line(line):
	"""A line of chord symbols (plus bar lines / repeat marks) and nothing else."""
	tokens = line.split()
	if not tokens:
		return False
	chords = 0
	for t in tokens:
		if is_chord(t):
			chords += 1
		elif not _FILLER_RE.match(t):
			return False
	if not chords:
		return False
	# A lone "A" or "C" is more likely a lyric word or a label than a chord line,
	# unless it is indented (chords sit over the middle of the lyric).
	if len(tokens) == 1 and len(tokens[0]) == 1 and not line.startswith("  "):
		return False
	return True


def is_section(line):
	s = line.strip()
	if not s:
		return False
	if _TRANSITION_RE.match(s) and s.upper() == s:
		return True
	return len(s) <= 40 and bool(_SECTION_RE.match(s))


def is_chordpro(text):
	"""True if the text already uses inline [Chord] markers or {directives}."""
	inline = re.findall(r"\[([^\]\n]{1,12})\]", text)
	if inline and sum(1 for c in inline if is_chord(c)) >= max(1, len(inline) // 2):
		return True
	return bool(re.search(r"^\s*\{(?:c|comment|soc|start_of_chorus|title|t)\s*[:}]", text, re.M))


def _chord_tokens(line):
	"""[(column, token, is_chord)] for the meaningful tokens of a chord line.
	Bar lines and dashes are dropped; repeat marks like (x2) are kept as text."""
	out = []
	for m in re.finditer(r"\S+", line):
		tok = m.group(0)
		if is_chord(tok):
			if tok.startswith("(") and tok.endswith(")"):
				tok = tok[1:-1]
			out.append((m.start(), tok, True))
		elif not re.match(r"^[|/\-–—.:*%]+$", tok):
			out.append((m.start(), tok, False))
	return out


def _merge(chord_line, lyric):
	"""Place each chord of `chord_line` into `lyric` at the same column. Repeat
	marks go at the end of the line."""
	tokens = _chord_tokens(chord_line)
	chords = [(c, t) for c, t, ok in tokens if ok]
	extras = [t for _, t, ok in tokens if not ok]
	width = max([c for c, _ in chords] + [0]) + 1
	if len(lyric) < width:
		lyric = lyric.ljust(width)
	for col, chord in reversed(chords):
		lyric = lyric[:col] + f"[{chord}]" + lyric[col:]
	lyric = lyric.rstrip()
	return (lyric + "  " + " ".join(extras)) if extras else lyric


def _chords_only(chord_line):
	return "  ".join(f"[{t}]" if ok else t for _, t, ok in _chord_tokens(chord_line))


def _section_label(line):
	s = line.strip().strip("[]()").rstrip(":").strip()
	if s.isupper():
		s = s.title()
	return s[:1].upper() + s[1:]


def _is_lyric(line):
	s = line.strip()
	return bool(s) and not is_chord_line(line) and not is_section(s)


def _drop_spurious_gaps(lines):
	"""Loosely spaced PDFs can put a blank line between every chord line and
	its lyric. When that is the common pattern, close those gaps."""
	direct = gapped = 0
	for i, ln in enumerate(lines[:-2]):
		if not is_chord_line(ln):
			continue
		if _is_lyric(lines[i + 1]):
			direct += 1
		elif not lines[i + 1].strip() and _is_lyric(lines[i + 2]):
			gapped += 1
	if gapped <= direct:
		return lines
	out = []
	for i, ln in enumerate(lines):
		if (
			not ln.strip() and out and is_chord_line(out[-1])
			and i + 1 < len(lines) and _is_lyric(lines[i + 1])
		):
			continue
		out.append(ln)
	return out


def to_chordpro(text):
	"""Convert chords-above-lyrics text to inline ChordPro. Already-ChordPro text
	is returned unchanged. Returns (chart, converted)."""
	text = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
	if not text.strip():
		return "", False
	if is_chordpro(text):
		return text.strip("\n"), False

	lines = [ln.rstrip() for ln in text.split("\n")]
	# Drop the shared left margin so chord columns line up with lyric columns.
	indents = [len(ln) - len(ln.lstrip()) for ln in lines if ln.strip()]
	margin = min(indents) if indents else 0
	lines = [ln[margin:] if len(ln) >= margin else ln.lstrip() for ln in lines]

	lines = _drop_spurious_gaps(lines)

	out = []
	converted = False
	i = 0
	while i < len(lines):
		line = lines[i]
		stripped = line.strip()
		if not stripped:
			if out and out[-1] != "":
				out.append("")
			i += 1
			continue
		if is_section(stripped):
			out.append("{c: %s}" % _section_label(stripped))
			converted = True
			i += 1
			continue
		labelled = _LABELLED_RE.match(stripped)
		if labelled and is_chord_line(labelled.group(2)) and not is_chord(labelled.group(1)):
			out.append("{c: %s}" % _section_label(labelled.group(1)))
			out.append(_chords_only(labelled.group(2)))
			converted = True
			i += 1
			continue
		if is_chord_line(line):
			converted = True
			nxt = lines[i + 1] if i + 1 < len(lines) else ""
			if nxt.strip() and not is_chord_line(nxt) and not is_section(nxt.strip()):
				out.append(_merge(line, nxt))
				i += 2
			else:
				out.append(_chords_only(line))
				i += 1
			continue
		out.append(stripped if not line.startswith(" ") else line.rstrip())
		i += 1

	while out and out[-1] == "":
		out.pop()
	return "\n".join(out), converted


def first_chord(chart):
	for c in re.findall(r"\[([^\]\n]+)\]", chart or ""):
		if is_chord(c):
			return c.split("/")[0]
	return ""


def parse_sheet(text):
	"""Split raw sheet text into title / key / notes / chart.

	The first meaningful line that is not chords, a section label or metadata
	is taken as the title. "Key: G" lines set the key; copyright / CCLI lines
	go to notes; lone page numbers are dropped."""
	text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
	title = ""
	key = ""
	notes = []
	body = []
	for line in text.split("\n"):
		s = line.strip()
		if s and _PAGE_NO_RE.match(s):
			continue
		km = _KEY_RE.match(s)
		if km:
			key = key or km.group(1)
			continue
		if s and _META_RE.match(s):
			inline_key = _KEY_INLINE_RE.search(s)
			if inline_key:
				key = key or inline_key.group(1)
			notes.append(s)
			continue
		if not title and s and not is_chord_line(line) and not is_section(s):
			inline_key = _KEY_INLINE_RE.search(s)
			if inline_key:
				key = key or inline_key.group(1)
				s = _KEY_INLINE_RE.sub("", s).strip(" -–()[]")
			title = re.sub(r"\s{2,}", " ", s)
			continue
		body.append(line)
	chart, _ = to_chordpro("\n".join(body))
	key_guessed = False
	if not key:
		key = first_chord(chart)
		key_guessed = bool(key)
	return {
		"title": title[:140],
		"song_key": key,
		"key_guessed": key_guessed,
		"notes": "\n".join(notes),
		"chart": chart,
		"has_chords": bool(re.search(r"\[[A-G]", chart)),
	}


def lyrics_only(chart):
	"""Plain lyrics (no chords or directives) — used for search."""
	text = re.sub(r"\{[^}]*\}", "", chart or "")
	text = re.sub(r"\[[^\]\n]*\]", "", text)
	return re.sub(r"[ \t]+", " ", text).strip()


def extract_pdf_pages(path):
	"""Text of each page, keeping horizontal spacing so chords stay over their
	syllables. Returns [] for scanned (image-only) PDFs."""
	from pypdf import PdfReader

	reader = PdfReader(path)
	pages = []
	for page in reader.pages:
		try:
			txt = page.extract_text(extraction_mode="layout", layout_mode_space_vertically=True)
		except Exception:
			txt = page.extract_text() or ""
		pages.append(txt or "")
	return pages


_KEY_NORM_RE = re.compile(r"^\s*([A-Ga-g])\s*(#|b|♯|♭|sharp|flat)?\s*(m|min|minor|maj|major)?\s*$", re.I)


def normalize_key(key):
	"""'g' -> 'G', 'bb' -> 'Bb', 'F# minor' -> 'F#m'. Returns '' if not a key."""
	m = _KEY_NORM_RE.match(key or "")
	if not m:
		return ""
	root = m.group(1).upper()
	acc = (m.group(2) or "").lower()
	acc = "#" if acc in ("#", "♯", "sharp") else "b" if acc in ("b", "♭", "flat") else ""
	quality = (m.group(3) or "").lower()
	return root + acc + ("m" if quality in ("m", "min", "minor") else "")
