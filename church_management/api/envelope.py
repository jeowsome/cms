"""Find your envelope number: the public name search and request form at
/envelope, and the administrators' page that answers the requests.

The search only ever gives back a name and its new number. What people send
in a request (birthday, gender, old number) is for administrators only.
"""
import re
import unicodedata
from difflib import SequenceMatcher

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, getdate

from church_management.api import permissions as perms
from church_management.church_management.doctype.music_team_registration.music_team_registration import clean_envelope

STATUSES = ("New", "Checking", "Done", "Declined")
MAX_RESULTS = 8


# ------------------------------------------------------------------ names


def _words(text):
	"""Plain lower-case words: "Ma. Peña-Cruz" -> [ma, pena, cruz]."""
	text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
	return re.findall(r"[a-z0-9]+", text)


def _matches(query, name):
	"""Every word typed starts a word of the name, in any order. Last names
	with a space may also be typed as one word (delacruz)."""
	q, n = _words(query), _words(name)
	if not q:
		return False
	return all(any(w.startswith(t) for w in n) for t in q) or "".join(q) in "".join(n)


def _close(query, name):
	a, b = " ".join(sorted(_words(query))), " ".join(sorted(_words(name)))
	return SequenceMatcher(None, a, b).ratio() >= 0.82


def _list():
	"""[{name, number}]: the approved list, and the requests answered since."""
	rows = [
		frappe._dict(number=r.number, name=f"{r.first_name} {r.last_name or ''}".strip(), old_number=r.old_number)
		for r in frappe.get_all("Envelope Assignment", fields=["number", "first_name", "last_name", "old_number"],
			order_by="number asc", limit_page_length=0)
	]
	seen = {(r.number, r.name.lower()) for r in rows}
	for r in frappe.get_all("Envelope Request", filters={"status": "Done", "number_given": [">", 0]},
			fields=["number_given", "first_name", "last_name"], order_by="number_given asc", limit_page_length=0):
		name = f"{r.first_name} {r.last_name}".strip()
		if (r.number_given, name.lower()) not in seen:
			rows.append(frappe._dict(number=r.number_given, name=name, old_number=None))
	return rows


# ------------------------------------------------------------------ public


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=300, seconds=10 * 60)  # everyone on the church Wi-Fi shares one address
def find(name):
	"""Names that match, with their new envelope numbers."""
	name = str(name or "")[:80]
	if len("".join(_words(name))) < 3:
		frappe.throw(_("Please type at least 3 letters of your name."))
	rows = _list()
	found = [r for r in rows if _matches(name, r.name)]
	close = not found
	if close:
		found = [r for r in rows if _close(name, r.name)]
	return {
		"results": [{"name": r.name, "number": r.number} for r in found[:MAX_RESULTS]],
		"more": len(found) > MAX_RESULTS,
		"close": bool(close and found),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=40, seconds=60 * 60)
def send_request(first_name=None, last_name=None, gender=None, birthday=None, member_since=None,
				 last_envelope_number=None, website=None):
	"""Someone whose name isn't on the list asks for it to be checked."""
	if website:
		return {"ok": True}  # hidden field only robots fill in
	first, last = (" ".join(str(v or "").split())[:60] for v in (first_name, last_name))
	if not first or not last:
		frappe.throw(_("Please enter your first and last name."))
	if gender not in ("Male", "Female"):
		frappe.throw(_("Please choose Male or Female."))
	try:
		birthday = getdate(birthday or None) if birthday else None
	except Exception:
		birthday = None
	if not birthday:
		frappe.throw(_("Please enter your birthday."))
	# Sent twice: the first one is still waiting.
	if not frappe.db.exists("Envelope Request", {"first_name": first, "last_name": last, "birthday": birthday, "status": ["in", ["New", "Checking"]]}):
		frappe.get_doc({
			"doctype": "Envelope Request", "first_name": first, "last_name": last, "gender": gender, "birthday": birthday,
			"member_since": str(member_since or "").strip()[:40],
			"last_envelope_number": clean_envelope(str(last_envelope_number or "")[:20])[:10], "status": "New",
		}).insert(ignore_permissions=True)
	return {"ok": True}


# ------------------------------------------------------------------ administrators


@frappe.whitelist()
def get_requests():
	"""Every request with likely matches on the list, and the next free number."""
	perms.require_admin()
	people = _list()
	rows = frappe.get_all(
		"Envelope Request",
		fields=["name", "first_name", "last_name", "gender", "birthday", "member_since", "last_envelope_number",
			"submitted_on", "status", "number_given", "admin_note", "handled_by", "handled_on"],
		order_by="creation desc", limit_page_length=0,
	)
	names = dict(frappe.get_all("User", filters={"name": ["in", list({r.handled_by for r in rows if r.handled_by}) or [""]]},
		fields=["name", "full_name"], as_list=True))
	for r in rows:
		full = f"{r.first_name} {r.last_name}"
		r["matches"] = [
			{"name": p.name, "number": p.number, "old_number": p.old_number}
			for p in people
			if (_close(full, p.name) or (r.last_envelope_number and p.old_number == r.last_envelope_number))
			and not (r.status == "Done" and p.number == r.number_given)
		][:4]
		for f in ("birthday", "submitted_on", "handled_on"):
			r[f] = str(r[f]) if r[f] else None
		r["handled_by"] = names.get(r.handled_by) or r.handled_by
	return {
		"rows": rows,
		"next_number": max([p.number for p in people] or [0]) + 1,
		"taken": {p.number: p.name for p in people},
	}


@frappe.whitelist(methods=["POST"])
def update_request(name, status, number_given=None, admin_note=None):
	perms.require_admin()
	if status not in STATUSES:
		frappe.throw(_("Unknown status."))
	doc = frappe.get_doc("Envelope Request", name)
	doc.status = status
	doc.number_given = cint(number_given) or None
	doc.admin_note = (admin_note or "").strip()
	doc.save(ignore_permissions=True)
	return {"ok": True}
