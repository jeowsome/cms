import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class PrintedFinanceReport(Document):
	"""A whole year's totals as printed in the yearly report. Shown on the
	Finance Report page; no balance or other figure is computed from it."""

	def validate(self):
		if min(flt(self.collected), flt(self.spent)) <= 0:
			frappe.throw(_("Enter the total collection and the total expenses."))
		if not 0 <= flt(self.white_gift) <= flt(self.collected):
			frappe.throw(_("White Gift is part of the total collection, so it cannot be more than it."))
