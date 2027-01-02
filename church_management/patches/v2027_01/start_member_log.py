"""Give every church member a permanent ID, and start the member audit log with
what is already known: who added each member and when, and the edits kept in
the version history."""
import json

import frappe

from church_management.church_management import member_log as log

SOURCE = "Recorded before the log started"


def execute():
	for name in frappe.get_all("Church Member", filters={"record_id": ["is", "not set"]}, pluck="name"):
		frappe.db.set_value("Church Member", name, "record_id", frappe.generate_hash(length=12), update_modified=False)

	logged = set(frappe.get_all("Church Member Log", pluck="record_id"))
	members = {m.name: m for m in frappe.get_all("Church Member", fields=["*"], limit_page_length=0) if m.record_id not in logged}
	for m in members.values():
		# What it held back then isn't known, only who added it and when.
		log.write(log.CREATED, m, [], timestamp=m.creation, user=m.owner, source=SOURCE)

	for v in frappe.get_all(
		"Version", filters={"ref_doctype": "Church Member"}, fields=["docname", "data", "owner", "creation"],
		order_by="creation asc", limit_page_length=0,
	):
		m = members.get(v.docname)
		if not m:
			continue
		changes = []
		for field, old, new in json.loads(v.data or "{}").get("changed") or []:
			if field in log.LABELS and field != "roles":
				old, new = str(old or "").strip(), str(new or "").strip()
				if old != new:
					changes.append({"field": field, "label": log.LABELS[field], "from": old, "to": new})
		if changes:
			log.write(log.EDITED, m, changes, timestamp=v.creation, user=v.owner, source=SOURCE)
