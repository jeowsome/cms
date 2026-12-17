"""Song library API — songs with chord charts, reusable tags, PDF import,
per-service setlists and public share links.

Any music role can read; Worship Leader / Music Team Leader / Admin can write.
Guests can open a song or setlist only through its share token, and only
while sharing is switched on.
"""
import json
import os
import re

import frappe
from frappe import _
from frappe.utils import getdate

from church_management import chordpro
from church_management.api import permissions as perms
from church_management.api.music_team import _emit

SONG_FIELDS = (
	"name", "title", "language", "artist", "song_key", "tempo", "time_signature",
	"needs_review", "modified",
)


def _parse(value, default=None):
	if value is None:
		return default
	if isinstance(value, str):
		try:
			return json.loads(value)
		except ValueError:
			return default
	return value


def _norm_title(title):
	return re.sub(r"[^a-z0-9]+", "", (title or "").lower())


def _tag_map():
	return {
		t.name: {"name": t.name, "color": t.color or "rose"}
		for t in frappe.get_all("Song Tag", fields=["name", "color"])
	}


def _tags_by_song(names=None):
	filters = {"parenttype": "Song"}
	if names is not None:
		if not names:
			return {}
		filters["parent"] = ["in", names]
	out = {}
	for r in frappe.get_all(
		"Song Tag Link", filters=filters, fields=["parent", "tag"], order_by="idx asc"
	):
		out.setdefault(r.parent, []).append(r.tag)
	return out


def _share_url(kind, token):
	return f"{frappe.utils.get_url()}/songs#/shared/{kind}/{token}" if token else ""


# ---------------------------------------------------------------------------
# Library
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_songs():
	"""Every song without its chart (the library filters client-side)."""
	perms.require_music_access()
	songs = frappe.get_all("Song", fields=list(SONG_FIELDS) + ["chart"], order_by="title asc")
	tags = _tags_by_song()
	for s in songs:
		s["has_chords"] = bool(re.search(r"\[[A-G]", s.pop("chart") or ""))
		s["tags"] = tags.get(s.name, [])
		s["modified"] = str(s["modified"])
	return {"songs": songs, "tags": list(_tag_map().values())}


@frappe.whitelist()
def search_lyrics(q):
	"""Names of songs whose lyrics contain `q` (title/artist are matched client-side)."""
	perms.require_music_access()
	q = (q or "").strip()
	if len(q) < 3:
		return []
	return frappe.get_all(
		"Song", filters={"lyrics_index": ["like", f"%{q}%"]}, pluck="name", limit=200
	)


def _song_dict(doc, include_private=True):
	tag_colors = _tag_map()
	out = {
		"name": doc.name,
		"title": doc.title,
		"language": doc.language,
		"artist": doc.artist or "",
		"song_key": doc.song_key or "",
		"tempo": doc.tempo or None,
		"time_signature": doc.time_signature or "",
		"chart": doc.chart or "",
		"notes": doc.notes or "",
		"youtube_url": doc.youtube_url or "",
		"tags": [tag_colors.get(t.tag, {"name": t.tag, "color": "rose"}) for t in doc.tags or []],
	}
	if include_private:
		out.update({
			"needs_review": doc.needs_review,
			"source_pdf": doc.source_pdf or "",
			"share_enabled": doc.share_enabled,
			"share_url": _share_url("song", doc.share_token) if doc.share_enabled else "",
			"modified": str(doc.modified),
		})
	return out


@frappe.whitelist()
def get_song(name):
	perms.require_music_access()
	doc = frappe.get_doc("Song", name)
	out = _song_dict(doc)
	out["used_on"] = [
		str(d) for d in frappe.db.sql(
			"""select distinct s.service_date from `tabWorship Setlist Item` i
			join `tabWorship Setlist` s on s.name = i.parent
			where i.song = %s order by s.service_date desc limit 5""",
			(name,), pluck=True,
		)
	]
	if not perms.is_worship_leader():
		out.pop("share_url", None)
	return out


@frappe.whitelist()
def save_song(data):
	"""Create or update a song. `data.tags` is a list of Song Tag names."""
	perms.require_worship_leader()
	data = _parse(data, {})
	name = data.get("name")
	doc = frappe.get_doc("Song", name) if name else frappe.new_doc("Song")
	for field in (
		"title", "language", "artist", "song_key", "time_signature", "chart",
		"notes", "youtube_url", "source_pdf",
	):
		if field in data:
			doc.set(field, data.get(field) or "")
	if "tempo" in data:
		doc.tempo = int(data.get("tempo") or 0) or None
	if "needs_review" in data:
		doc.needs_review = 1 if data.get("needs_review") else 0
	if "tags" in data:
		doc.set("tags", [{"tag": t} for t in _ensure_tags(data.get("tags") or [])])
	if name:
		doc.save(ignore_permissions=True)
	else:
		doc.insert(ignore_permissions=True)
	_emit("song_saved", {"song": doc.name})
	return _song_dict(doc)


def _ensure_tags(tags):
	"""Tag names, creating any that do not exist yet (typed in the tag picker)."""
	out = []
	for t in tags:
		t = (t or "").strip()
		if not t or t in out:
			continue
		if not frappe.db.exists("Song Tag", t):
			frappe.get_doc({"doctype": "Song Tag", "tag_name": t}).insert(ignore_permissions=True)
		out.append(t)
	return out


@frappe.whitelist()
def delete_song(name):
	perms.require_worship_leader()
	used = frappe.db.sql(
		"""select s.service_date from `tabWorship Setlist Item` i
		join `tabWorship Setlist` s on s.name = i.parent where i.song = %s
		order by s.service_date desc""",
		(name,), pluck=True,
	)
	if used:
		frappe.throw(_("This song is in the setlist for {0}. Remove it there first.").format(
			", ".join(str(d) for d in used[:3])
		))
	frappe.delete_doc("Song", name, ignore_permissions=True)
	_emit("song_deleted", {"song": name})
	return {"ok": True}


@frappe.whitelist()
def set_song_share(name, enabled):
	perms.require_worship_leader()
	doc = frappe.get_doc("Song", name)
	doc.share_enabled = 1 if frappe.utils.cint(enabled) else 0
	doc.save(ignore_permissions=True)
	return {"share_enabled": doc.share_enabled, "share_url": _share_url("song", doc.share_token) if doc.share_enabled else ""}


@frappe.whitelist()
def convert_chart(text):
	"""Chords-above-lyrics text → inline ChordPro (used on paste in the editor)."""
	perms.require_worship_leader()
	chart, converted = chordpro.to_chordpro(text)
	return {"chart": chart, "converted": converted}


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------


@frappe.whitelist()
def list_tags():
	perms.require_music_access()
	counts = dict(frappe.db.sql(
		"select tag, count(distinct parent) from `tabSong Tag Link` where parenttype='Song' group by tag"
	))
	return [
		{**t, "count": counts.get(t.name, 0)}
		for t in frappe.get_all("Song Tag", fields=["name", "color", "description"], order_by="name asc")
	]


@frappe.whitelist()
def save_tag(tag_name, color="rose", description="", name=None):
	perms.require_worship_leader()
	tag_name = (tag_name or "").strip()
	if not tag_name:
		frappe.throw(_("Tag name is required."))
	if name and name != tag_name:
		if frappe.db.exists("Song Tag", tag_name):
			frappe.throw(_("A tag named {0} already exists.").format(tag_name))
		from frappe.model.rename_doc import rename_doc

		rename_doc("Song Tag", name, tag_name, ignore_permissions=True, show_alert=False)
	doc = frappe.get_doc("Song Tag", tag_name) if frappe.db.exists("Song Tag", tag_name) else frappe.new_doc("Song Tag")
	doc.tag_name = tag_name
	doc.color = color or "rose"
	doc.description = description or ""
	doc.save(ignore_permissions=True)
	_emit("song_tags_changed")
	return {"name": doc.name, "color": doc.color, "description": doc.description}


@frappe.whitelist()
def delete_tag(name):
	"""Delete a tag and take it off every song that has it."""
	perms.require_worship_leader()
	frappe.db.delete("Song Tag Link", {"tag": name})
	frappe.delete_doc("Song Tag", name, ignore_permissions=True, force=True)
	_emit("song_tags_changed")
	return {"ok": True}


# ---------------------------------------------------------------------------
# PDF import
# ---------------------------------------------------------------------------


def _title_from_filename(filename):
	base = os.path.splitext(os.path.basename(filename or ""))[0]
	base = re.sub(r"^\s*\d+\s*[-_.)]\s*", "", base)  # "012 - Song" → "Song"
	base = re.sub(r"[_]+", " ", base)
	return re.sub(r"\s{2,}", " ", base).strip()


def _existing_titles():
	return {_norm_title(s.title): s.name for s in frappe.get_all("Song", fields=["name", "title"])}


@frappe.whitelist()
def parse_pdf(file_url, split="file"):
	"""Read an uploaded PDF and propose one song per file (or per page).
	Nothing is saved; the import screen reviews these drafts first."""
	perms.require_worship_leader()
	name = frappe.db.get_value(
		"File", {"file_url": file_url, "owner": frappe.session.user}, order_by="creation desc"
	) or (perms.is_admin() and frappe.db.get_value("File", {"file_url": file_url}))
	if not name:
		frappe.throw(_("You can only import files you uploaded."), frappe.PermissionError)
	file_doc = frappe.get_doc("File", name)
	fallback = _title_from_filename(file_doc.file_name)
	try:
		pages = chordpro.extract_pdf_pages(file_doc.get_full_path())
	except Exception:
		frappe.log_error(title="Song PDF import failed")
		return [{"file_url": file_url, "file_name": file_doc.file_name, "error": _("This PDF could not be read.")}]

	texts = pages if split == "page" else ["\n\n".join(pages)]
	existing = _existing_titles()
	drafts = []
	for i, text in enumerate(texts):
		sheet = chordpro.parse_sheet(text)
		title = sheet["title"]
		if split != "page" and (not title or len(title) > 60):
			title = fallback or title
		title = title or (f"{fallback} (page {i + 1})" if split == "page" else fallback)
		drafts.append({
			"file_url": file_url,
			"file_name": file_doc.file_name,
			"page": i + 1 if split == "page" else None,
			"title": title,
			"song_key": chordpro.normalize_key(sheet["song_key"]),
			"key_guessed": sheet["key_guessed"],
			"notes": sheet["notes"],
			"chart": sheet["chart"],
			"has_chords": sheet["has_chords"],
			"no_text": not text.strip(),
			"duplicate_of": existing.get(_norm_title(title)),
		})
	return drafts


@frappe.whitelist()
def create_songs(songs):
	"""Save reviewed import drafts. Each song gets the source PDF attached."""
	perms.require_worship_leader()
	songs = _parse(songs, [])
	created = []
	for s in songs:
		doc = frappe.get_doc({
			"doctype": "Song",
			"title": s.get("title"),
			"language": s.get("language") or "English",
			"artist": s.get("artist") or "",
			"song_key": s.get("song_key") or "",
			"chart": s.get("chart") or "",
			"notes": s.get("notes") or "",
			"needs_review": 1,
			"tags": [{"tag": t} for t in _ensure_tags(s.get("tags") or [])],
		})
		doc.insert(ignore_permissions=True)
		if s.get("file_url"):
			_attach_pdf(doc, s["file_url"])
		created.append({"name": doc.name, "title": doc.title})
	_emit("song_saved", {"count": len(created)})
	return created


def _attach_pdf(song, file_url):
	"""Point the song at its PDF. The first song claims the uploaded File; songs
	split from the same PDF get their own File record for the same file."""
	unclaimed = frappe.db.get_value(
		"File",
		{"file_url": file_url, "owner": frappe.session.user, "attached_to_name": ["is", "not set"]},
		order_by="creation desc",
	)
	src = frappe.get_doc("File", unclaimed or {"file_url": file_url})
	if unclaimed:
		src.attached_to_doctype = "Song"
		src.attached_to_name = song.name
		src.attached_to_field = "source_pdf"
		src.save(ignore_permissions=True)
	else:
		frappe.get_doc({
			"doctype": "File",
			"file_url": file_url,
			"file_name": src.file_name,
			"is_private": src.is_private,
			"attached_to_doctype": "Song",
			"attached_to_name": song.name,
			"attached_to_field": "source_pdf",
		}).insert(ignore_permissions=True)
	song.db_set("source_pdf", file_url)


# ---------------------------------------------------------------------------
# Setlists
# ---------------------------------------------------------------------------


def setlists_for_dates(dates):
	"""{iso date: setlist dict} for the given service dates (used by the
	worship plan and the member schedule)."""
	dates = sorted({str(d) for d in dates if d})
	if not dates:
		return {}
	lists = frappe.get_all(
		"Worship Setlist",
		filters={"service_date": ["in", dates]},
		fields=["name", "service_date", "title", "share_enabled", "share_token"],
	)
	if not lists:
		return {}
	items = frappe.db.sql(
		"""select i.parent, i.song, i.song_key, i.section, i.notes, s.title, s.song_key as original_key, s.language
		from `tabWorship Setlist Item` i join `tabSong` s on s.name = i.song
		where i.parent in %(p)s order by i.idx asc""",
		{"p": [s.name for s in lists]}, as_dict=True,
	)
	by_parent = {}
	for it in items:
		by_parent.setdefault(it.parent, []).append({
			"song": it.song, "title": it.title, "song_key": it.song_key or "",
			"original_key": it.original_key or "", "language": it.language, "notes": it.notes or "",
			"section": it.section or "",
		})
	leader = perms.is_music_leader()
	return {
		str(s.service_date): {
			"name": s.name,
			"title": s.title or "",
			"items": by_parent.get(s.name, []),
			"share_enabled": s.share_enabled,
			"share_url": _share_url("setlist", s.share_token) if (s.share_enabled and (leader or perms.leads_service(s.service_date))) else "",
		}
		for s in lists
	}


@frappe.whitelist()
def save_setlist(service_date, items, title=None):
	"""Replace the songs of the setlist for `service_date` (creating it).
	The worship leader of either service that day, or a Music Team Leader."""
	service_date = str(getdate(service_date))
	perms.require_lead_or_leader(service_date)
	items = _parse(items, [])
	name = frappe.db.get_value("Worship Setlist", {"service_date": service_date})
	doc = frappe.get_doc("Worship Setlist", name) if name else frappe.new_doc("Worship Setlist")
	doc.service_date = service_date
	if title is not None:
		doc.title = title
	doc.set("items", [
		{
			"song": it.get("song"), "song_key": it.get("song_key") or "",
			"section": (it.get("section") or "").strip(), "notes": it.get("notes") or "",
		}
		for it in items if it.get("song")
	])
	before = [(r.song, r.song_key or "", r.section or "") for r in (frappe.get_doc("Worship Setlist", name).items if name else [])]
	if name:
		doc.save(ignore_permissions=True)
	else:
		doc.insert(ignore_permissions=True)
	_emit("setlist_updated", {"sunday_date": service_date})
	out = setlists_for_dates([service_date]).get(service_date)
	# Tell that Sunday's lineup when the songs, keys or order change (notes
	# alone don't). Quick successive edits update one unread alert.
	after = [(r.song, r.song_key or "", r.section or "") for r in doc.items]
	if after != before:
		from church_management.api import music_schedule as ms

		titles = [f"{it['title']} ({it['song_key'] or it['original_key'] or '—'})" for it in (out or {}).get("items", [])]
		ms.alert_lineup(
			service_date, f"Songs updated for {ms._fmt_date(service_date)}",
			"; ".join(titles) if titles else "The setlist was cleared.", "songs", merge_minutes=120,
		)
	return out


@frappe.whitelist()
def set_setlist_share(service_date, enabled):
	service_date = str(getdate(service_date))
	perms.require_lead_or_leader(service_date)
	name = frappe.db.get_value("Worship Setlist", {"service_date": service_date})
	if not name:
		frappe.throw(_("Add songs to this setlist first."))
	doc = frappe.get_doc("Worship Setlist", name)
	doc.share_enabled = 1 if frappe.utils.cint(enabled) else 0
	doc.save(ignore_permissions=True)
	return setlists_for_dates([service_date]).get(service_date)


def _setlist_payload(doc):
	songs = {
		s.name: s for s in (
			frappe.get_doc("Song", n) for n in {it.song for it in doc.items or []}
		)
	}
	return {
		"name": doc.name,
		"service_date": str(doc.service_date),
		"title": doc.title or "",
		"items": [
			{
				**_song_dict(songs[it.song], include_private=False),
				"setlist_key": it.song_key or "",
				"setlist_notes": it.notes or "",
				"setlist_section": it.section or "",
			}
			for it in doc.items or [] if it.song in songs
		],
	}


@frappe.whitelist()
def get_setlist(name):
	"""A setlist with every song's full chart, for practice mode."""
	perms.require_music_access()
	return _setlist_payload(frappe.get_doc("Worship Setlist", name))


# ---------------------------------------------------------------------------
# Public share links (guest)
# ---------------------------------------------------------------------------


def _by_token(doctype, token):
	token = (token or "").strip()
	name = token and frappe.db.get_value(doctype, {"share_token": token, "share_enabled": 1})
	if not name:
		frappe.throw(_("This link is not shared or no longer exists."), frappe.DoesNotExistError)
	return frappe.get_doc(doctype, name)


@frappe.whitelist(allow_guest=True)
def get_shared_song(token):
	return _song_dict(_by_token("Song", token), include_private=False)


@frappe.whitelist(allow_guest=True)
def get_shared_setlist(token):
	return _setlist_payload(_by_token("Worship Setlist", token))
