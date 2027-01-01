"""The church calendar's audit log page: who created, edited or deleted an
activity, when, and what changed. For planning admins (Administrator,
Finance Team, the pastor, Pasig Admin); entries can't be changed or removed.
"""
import json

import frappe

from church_management.api import permissions as perms

FIELDS = [
	"name", "timestamp", "user", "user_name", "action", "source", "batch", "activity", "title",
	"department", "year", "activity_date", "changes",
]
MAX_ROWS = 1000


@frappe.whitelist()
def search(from_date=None, to_date=None, user=None, action=None, department=None, year=None, activity=None,
		   text=None, limit=500):
	perms.require_planning_admin()
	filters = []
	if from_date:
		filters.append(["timestamp", ">=", f"{from_date} 00:00:00"])
	if to_date:
		filters.append(["timestamp", "<=", f"{to_date} 23:59:59.999999"])
	for field, value in (("user", user), ("action", action), ("department", department), ("activity", activity)):
		if value:
			filters.append([field, "=", value])
	if year:
		filters.append(["year", "=", int(year)])
	or_filters = None
	if text:
		like = f"%{text.strip()}%"
		or_filters = [[f, "like", like] for f in ("title", "summary", "source", "user_name")]
	limit = min(max(int(limit or 500), 1), MAX_ROWS)
	rows = frappe.get_all(
		"Church Activity Log", filters=filters, or_filters=or_filters, fields=FIELDS,
		order_by="timestamp desc, creation desc", limit_page_length=limit + 1,
	)
	more = len(rows) > limit
	rows = rows[:limit]
	alive = set(frappe.get_all("Church Activity", filters={"name": ["in", [r.activity for r in rows] or [""]]}, pluck="name"))
	for r in rows:
		r["timestamp"] = str(r.timestamp)
		r["activity_date"] = str(r.activity_date) if r.activity_date else None
		r["changes"] = json.loads(r.changes or "[]")
		r["exists"] = r.activity in alive
	return {"rows": rows, "more": more}


@frappe.whitelist()
def options():
	"""Pickers for the page's filters."""
	perms.require_planning_admin()
	return {
		"users": frappe.get_all("Church Activity Log", fields=["user as value", "user_name as label"], distinct=True, order_by="user_name asc"),
		"departments": [d for d in frappe.get_all("Church Activity Log", pluck="department", distinct=True, order_by="department asc") if d],
		"years": [y for y in frappe.get_all("Church Activity Log", pluck="year", distinct=True, order_by="year asc") if y],
	}
