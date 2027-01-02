"""Load the approved 2027 envelope numbers for the public name search.

The list (number, first_name, last_name, old_number) is kept in
people_envelopes.json on the server only, never in git, because the
repository is public. Member records keep their old numbers; only the link to
each record is stored."""
import json
import os

import frappe


def execute():
	path = os.path.join(os.path.dirname(__file__), "people_envelopes.json")
	if not os.path.exists(path):
		print("people_envelopes.json is not here: no envelope numbers loaded")
		return
	with open(path) as f:
		people = json.load(f)
	for p in people:
		if frappe.db.exists("Envelope Assignment", str(p["number"])):
			continue
		member = p["old_number"] if p["old_number"] and frappe.db.exists("Church Member", p["old_number"]) else None
		frappe.get_doc({"doctype": "Envelope Assignment", **p, "member": member}).insert(ignore_permissions=True)
