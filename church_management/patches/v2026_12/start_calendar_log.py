"""Start the church calendar's audit log with what is already known: who
created each activity and when, and the edits kept in its version history."""
import json

import frappe
from frappe.utils import cint, flt, strip_html

from church_management.church_management import calendar_log as log


def execute():
	logged = set(frappe.get_all("Church Activity Log", pluck="activity"))
	rows = {a.name: a for a in frappe.get_all("Church Activity", fields=["*"], limit_page_length=0)}
	for a in rows.values():
		if a.name in logged:
			continue
		# What it held back then isn't known, only who added it and when.
		log.write(log.CREATED, a, [], timestamp=a.creation, user=a.owner, source="Recorded before the log started")

	for v in frappe.get_all(
		"Version", filters={"ref_doctype": "Church Activity"}, fields=["docname", "data", "owner", "creation"],
		order_by="creation asc", limit_page_length=0,
	):
		a = rows.get(v.docname)
		if not a or a.name in logged:
			continue
		changes = []
		for field, old, new in json.loads(v.data or "{}").get("changed") or []:
			label = log.LABELS.get(field) or {
				"start_date": "Start date", "end_date": "End date", "all_day": "All day",
				"start_time": "Start time", "end_time": "End time",
			}.get(field)
			if label:
				old, new = _text(field, old), _text(field, new)
				if old != new:
					changes.append({"field": field, "label": label, "from": old, "to": new})
		if changes:
			log.write(log.EDITED, a, changes, timestamp=v.creation, user=v.owner, source="Recorded before the log started")


def _text(field, v):
	if field in log.CHECKS or field == "all_day":
		return "Yes" if cint(v) else "No"
	if field in log.MONEY and not isinstance(v, str):
		return f"₱{flt(v):,.2f}" if flt(v) else ""
	return strip_html(str(v or "")).strip()
