"""The member audit log: who added, edited or removed a church member, when,
and what changed — the envelope number included.

Called from the Church Member controller, so the Members page, collection
entry, the music team pages and the desk all leave the same trail. Entries
are tied to the member's permanent `record_id`, never to the envelope number:
numbers are handed to other people when families are renumbered.

Callers may name how a change was made with `through()`:

	with member_log.through("2027 envelope numbers"):
		doc.save()

To renumber many members at once, save every new `envelope_number` first (that
writes the log) and rename the records afterwards; renames that only catch up
with a saved number are not logged twice.
"""
import json
from contextlib import contextmanager

import frappe
from frappe.utils import cint, getdate

# In the order they are shown. "roles" is read from two child tables.
LABELS = {
	"envelope_number": "Envelope number", "member_number": "Member number", "firstname": "First name",
	"lastname": "Last name", "nickname": "Nickname", "gender": "Gender", "birthday": "Birthday",
	"address": "Address", "contact_number": "Contact number", "email_address": "Email",
	"member_since": "Member since", "ministry": "Ministry", "roles": "Music roles",
}
CREATED, EDITED, DELETED = "Created", "Edited", "Deleted"


@contextmanager
def through(source):
	"""Tag every change made inside with `source` and one shared batch id."""
	before = frappe.flags.member_log
	frappe.flags.member_log = frappe._dict(source=source, batch=frappe.generate_hash(length=10))
	try:
		yield
	finally:
		frappe.flags.member_log = before


def full_name(m):
	return " ".join(p.strip() for p in (m.get("firstname"), m.get("lastname")) if p and p.strip())


def show(field, m):
	"""One field of a member as text; "" when empty."""
	if field == "ministry":
		return ", ".join(sorted(r.ministry for r in m.get("ministry") or [] if r.ministry))
	if field == "roles":
		prefs = {p.music_team_tag: p for p in m.get("music_role_preference") or []}
		out = []
		for tag in sorted({t.music_team_tag for t in m.get("music_team_tag") or []} | set(prefs)):
			p = prefs.get(tag)
			notes = [f"skill {p.skill_level}"] if p and p.skill_level else []
			if p and cint(p.preferred):
				notes.append("preferred")
			out.append(f"{tag} ({', '.join(notes)})" if notes else tag)
		return ", ".join(out)
	v = m.get(field)
	if field == "birthday":
		return getdate(v).strftime("%b %-d, %Y") if v else ""
	return str(v or "").strip()


def changes_between(old, new):
	"""[{field, label, from, to}] for every tracked field that differs."""
	out = []
	for f, label in LABELS.items():
		a, b = show(f, old), show(f, new)
		if a != b:
			out.append({"field": f, "label": label, "from": a, "to": b})
	return out


def write(action, m, changes=None, **extra):
	ctx = frappe.flags.member_log or {}
	if changes is None:  # created or deleted: everything the record held
		held = [(f, label, show(f, m)) for f, label in LABELS.items()]
		gone = action == DELETED
		changes = [{"field": f, "label": label, "from": v if gone else "", "to": "" if gone else v} for f, label, v in held if v]
	doc = frappe.get_doc({
		"doctype": "Church Member Log", "action": action, "source": ctx.get("source"), "batch": ctx.get("batch"),
		"record_id": m.get("record_id"), "member_name": full_name(m), "envelope_number": m.get("envelope_number"),
		"summary": "\n".join(f"{c['label']}: {c['from'] or 'blank'} → {c['to'] or 'blank'}" for c in changes),
		"changes": json.dumps(changes, ensure_ascii=False),
		**extra,
	})
	doc.flags.from_member_log = True
	doc.flags.backfill = "timestamp" in extra
	doc.insert(ignore_permissions=True)
	return doc


# ------------------------------------------------------------------ hooks


def on_create(doc):
	write(CREATED, doc)


def on_edit(doc):
	before = doc.get_doc_before_save()
	if not before:
		return  # a new member: on_create logs it
	changes = changes_between(before, doc)
	if changes:
		write(EDITED, doc, changes)


def on_rename(doc, old, new, merge=False):
	label = LABELS["envelope_number"]
	if merge:
		write(EDITED, doc, [{"field": "merge", "label": "Merged record", "from": old, "to": new}])
	elif doc.envelope_number == old:
		# Renamed on the desk: the number follows the record's new name.
		doc.db_set("envelope_number", new)
		write(EDITED, doc, [{"field": "envelope_number", "label": label, "from": old, "to": new}])


def on_delete(doc):
	write(DELETED, doc)
