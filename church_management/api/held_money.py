"""Cash on Hand page: the counted cash and GCash, and the money held aside.
Finance Team / System Manager only."""
import frappe
from frappe.utils import flt

from church_management.api import permissions as perms
from church_management.church_management import creditors as cred
from church_management.church_management import disbursement_audit as audit
from church_management.church_management import held_money as held


@frappe.whitelist()
def get():
	perms.require_finance()
	return {"boxes": [p for p in (held.position(c) for c in held.CHANNELS) if p], "owed": cred.who_we_owe()["total"]}


@frappe.whitelist()
def add_entry(channel, direction, posting_date, amount, description, received_by=None, reference=None):
	"""Money put with, or taken from, what is held aside, outside any debt."""
	perms.require_finance()
	e = frappe.get_doc({"doctype": "Held Money Entry", "channel": channel, "direction": direction, "posting_date": posting_date,
						"amount": flt(amount), "description": description, "received_by": received_by, "reference": reference})
	e.insert(ignore_permissions=True)
	e.flags.ignore_permissions = True
	e.submit()
	return get()


@frappe.whitelist()
def cancel_entry(name, reason):
	perms.require_finance()
	audit.require_reason(reason, frappe._("cancelling this entry"))
	e = frappe.get_doc("Held Money Entry", name)
	e.flags.audit_reason = reason
	e.flags.ignore_permissions = True
	e.cancel()
	return get()
