import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class PrintedFinanceReport(Document):
	"""A whole year as printed in the yearly report. Shown on the Finance
	Report page and compared there with the system's own records; no balance is
	computed from it."""

	def validate(self):
		if min(flt(self.collected), flt(self.spent)) <= 0:
			frappe.throw(_("Enter the total collection and the total expenses."))
		if not 0 <= flt(self.white_gift) <= flt(self.collected):
			frappe.throw(_("White Gift is part of the total collection, so it cannot be more than it."))
		# A printed report can hold a mistake of its own, so this only warns
		for section, total in (("Collection", self.collected), ("Expense", self.spent)):
			lines = [flt(r.amount) for r in self.lines if r.section == section]
			if lines and abs(sum(lines) - flt(total)) > 0.01:
				frappe.msgprint(_("The {0} lines add up to ₱{1:,.2f}, but the total is ₱{2:,.2f}.").format(section, sum(lines), flt(total)))
