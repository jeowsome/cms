import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from church_management.white_gift import guard_adjustment_log


class WhiteGiftBudget(Document):
	"""Per budget year: the previous balance counted by hand, with its history."""

	def validate(self):
		if cint(self.budget_year) < 2000:
			frappe.throw(_("Budget year is required."))
		if self.is_new() and self.opening_balance and not self.flags.via_adjustment:
			frappe.throw(_("Set the previous balance with Adjust, so the change and its reason are recorded."))
		guard_adjustment_log(self, "balance_adjustments", "opening_balance")
