import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, nowdate


class HeldMoneyEntry(Document):
	"""One movement of the money held aside (see held_money)."""

	def validate(self):
		from church_management.church_management import held_money as held

		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be more than zero."))
		if len((self.description or "").strip()) < 5:
			frappe.throw(_("Say what this is for (at least 5 characters)."))
		box = held.position(self.channel)
		if not box:
			frappe.throw(_("Confirm a Year Opening with the {0} count first.").format(self.channel))
		if not f"{box['year']}-01-01" <= str(getdate(self.posting_date)) <= nowdate():
			frappe.throw(_("The date must be from January 1, {0} up to today.").format(box["year"]))
		if self.direction == "Out" and flt(self.amount) - box["held"] > 0.005:
			frappe.throw(_("Only ₱{0:,.2f} is held aside in {1}.").format(box["held"], self.channel))

	def on_submit(self):
		self._log(f"Held Money {self.direction}", self.description)

	def on_cancel(self):
		self._log("Held Money Cancelled", self.flags.audit_reason)

	def _log(self, action, reason):
		frappe.get_doc({
			"doctype": "Disbursement Audit Log", "action": action, "year": getdate(self.posting_date).year,
			"line_label": f"Held {self.channel}", "amount": flt(self.amount), "reason": reason,
			"summary": f"{self.channel} {self.direction.lower()}: ₱{flt(self.amount):,.2f}, {self.description}",
			"reference_doctype": "Held Money Entry", "reference_name": self.name,
		}).insert(ignore_permissions=True)
