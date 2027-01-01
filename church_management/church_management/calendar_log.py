"""The church calendar's audit log: who created, edited or deleted an
activity, when, and what changed.

Called from the Church Activity controller, so every path — the calendar, the
GPOA planner, dates made by a regular activity, the desk — leaves the same
trail. Values are stored the way people read them ("Sat, Jan 9, 2027"), so an
entry still makes sense after the activity, venue or rule is gone.

Callers may name how a change was made with `through()`:

	with calendar_log.through("Regular activity: YP Fellowship"):
		doc.save()
"""
import json
from contextlib import contextmanager

import frappe
from frappe.utils import cint, flt, getdate, strip_html

from church_management.church_management import church_calendar as cal

# In the order they are shown. "date" and "time" are read from several fields.
LABELS = {
	"title": "Title", "department": "Department", "status": "Status", "date": "Date", "time": "Time",
	"gpoa": "Calendar year", "venue": "Venue", "location_details": "Place details",
	"service_relation": "Worship service", "pastor_approval": "Pastor's approval",
	"approval_remarks": "Pastor's remarks", "budget": "Budget", "sponsored": "Sponsored",
	"sponsored_by": "Sponsored by", "pledged_amount": "Pledged amount", "transport_needed": "Van / transport",
	"headcount": "Headcount", "details": "Description", "notes": "Notes", "is_public": "On the public calendar",
}
MONEY = ("budget", "pledged_amount")
CHECKS = ("sponsored", "transport_needed", "is_public")
COMPOSITE = {"date": ("start_date", "end_date"), "time": ("all_day", "start_time", "end_time")}
CREATED, EDITED, DELETED = "Created", "Edited", "Deleted"


@contextmanager
def through(source):
	"""Tag every change made inside with `source` and one shared batch id."""
	before = frappe.flags.calendar_log
	frappe.flags.calendar_log = frappe._dict(source=source, batch=frappe.generate_hash(length=10))
	try:
		yield
	finally:
		frappe.flags.calendar_log = before


def _day(d):
	return getdate(d).strftime("%a, %b %-d, %Y")


def show(field, a):
	"""One field of an activity as text; "" when empty."""
	if field == "date":
		if not a.get("start_date"):
			return "No date yet"
		start, end = getdate(a.get("start_date")), getdate(a.get("end_date") or a.get("start_date"))
		return _day(start) if start == end else f"{_day(start)} – {_day(end)}"
	if field == "time":
		if not a.get("start_date"):
			return ""
		if cint(a.get("all_day")):
			return "All day"
		if cal.time_not_set(a):
			return "Time not set"
		return f"{cal.fmt_time(a.get('start_time'))}–{cal.fmt_time(a.get('end_time'))}"
	v = a.get(field)
	if field in MONEY:
		return f"₱{flt(v):,.2f}" if flt(v) else ""
	if field in CHECKS:
		return "Yes" if cint(v) else "No"
	if field == "headcount":
		return str(cint(v)) if cint(v) else ""
	return str(v or "").strip()


def changes_between(old, new):
	"""[{field, label, from, to}] for every tracked field that differs."""
	out = []
	for f, label in LABELS.items():
		a, b = show(f, old) if old else "", show(f, new) if new else ""
		if a != b:
			out.append({"field": f, "label": label, "from": a, "to": b})
	return out


def summarise(changes):
	def short(v):
		v = " ".join(strip_html(v or "").split())
		return (v[:80] + "…") if len(v) > 80 else (v or "blank")

	return "\n".join(f"{c['label']}: {short(c['from'])} → {short(c['to'])}" for c in changes)


def _snapshot(a):
	"""What an activity held when it was created or deleted: filled-in fields."""
	side = [(f, label, show(f, a)) for f, label in LABELS.items()]
	return [(f, label, v) for f, label, v in side if v and not (f in CHECKS and v == "No")]


def write(action, a, changes=None, **extra):
	ctx = frappe.flags.calendar_log or {}
	if changes is None:
		snap = _snapshot(a)
		changes = [
			{"field": f, "label": label, "from": v if action == DELETED else "", "to": "" if action == DELETED else v}
			for f, label, v in snap
		]
		summary = "\n".join(f"{label}: {' '.join(v.split())[:80]}" for _f, label, v in snap)
	else:
		summary = summarise(changes)
	year = frappe.db.get_value("GPOA", a.get("gpoa"), "year") if a.get("gpoa") else None
	if not year and a.get("start_date"):
		year = getdate(a.get("start_date")).year
	doc = frappe.get_doc({
		"doctype": "Church Activity Log", "action": action, "source": ctx.get("source"), "batch": ctx.get("batch"),
		"activity": a.get("name"), "title": a.get("title"), "department": a.get("department"), "year": year,
		"activity_date": a.get("start_date") or None, "summary": summary,
		"changes": json.dumps(changes, ensure_ascii=False),
		**extra,
	})
	doc.flags.backfill = "timestamp" in extra
	doc.insert(ignore_permissions=True)
	return doc


# ------------------------------------------------------------------ hooks


def on_create(doc):
	write(CREATED, doc)


def on_edit(doc):
	before = doc.get_doc_before_save()
	if not before:
		return  # a new activity: on_create logs it
	changes = changes_between(before, doc)
	if changes:
		write(EDITED, doc, changes)


def on_delete(doc):
	write(DELETED, doc)
