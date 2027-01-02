"""The member change log page: who added, edited or removed a church member,
when, and what changed. Finance Team and administrators only, like the
Members page; entries can't be changed or removed.
"""
import json

import frappe

from church_management.api import permissions as perms

FIELDS = [
	"name", "timestamp", "user", "user_name", "action", "source", "batch", "record_id", "member_name",
	"envelope_number", "changes",
]
MAX_ROWS = 1000


@frappe.whitelist()
def search(from_date=None, to_date=None, user=None, action=None, member=None, numbers_only=None, text=None, limit=500):
	"""`member` is a Church Member's record_id; `numbers_only` keeps envelope number changes."""
	perms.require_finance()
	filters = []
	if from_date:
		filters.append(["timestamp", ">=", f"{from_date} 00:00:00"])
	if to_date:
		filters.append(["timestamp", "<=", f"{to_date} 23:59:59.999999"])
	for field, value in (("user", user), ("action", action), ("record_id", member)):
		if value:
			filters.append([field, "=", value])
	if frappe.utils.cint(numbers_only):
		filters += [["action", "=", "Edited"], ["summary", "like", "Envelope number: %"]]
	or_filters = None
	if text and text.strip():
		like = f"%{text.strip()}%"
		or_filters = [[f, "like", like] for f in ("member_name", "envelope_number", "summary", "source", "user_name")]
	limit = min(max(int(limit or 500), 1), MAX_ROWS)
	rows = frappe.get_all(
		"Church Member Log", filters=filters, or_filters=or_filters, fields=FIELDS,
		order_by="timestamp desc, creation desc", limit_page_length=limit + 1,
	)
	more = len(rows) > limit
	rows = rows[:limit]
	now = {
		m.record_id: m.envelope_number
		for m in frappe.get_all("Church Member", filters={"record_id": ["in", list({r.record_id for r in rows}) or [""]]},
			fields=["record_id", "envelope_number"], limit_page_length=0)
	}
	for r in rows:
		r["timestamp"] = str(r.timestamp)
		r["changes"] = json.loads(r.changes or "[]")
		r["exists"] = r.record_id in now
		r["number_now"] = now.get(r.record_id)
	return {"rows": rows, "more": more}


@frappe.whitelist()
def options():
	"""Pickers for the page's filters."""
	perms.require_finance()
	return {"users": frappe.get_all("Church Member Log", fields=["user as value", "user_name as label"], distinct=True, order_by="user_name asc")}
