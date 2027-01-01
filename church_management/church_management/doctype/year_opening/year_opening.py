import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from church_management.church_management import finance as fin


class YearOpening(Document):
	"""The beginning balance of each fund for one year, confirmed by finance.

	Changed only through church_management.api.year_opening, which asks for a
	reason to reopen and writes the audit log."""

	def validate(self):
		if cint(self.year) < 2000:
			frappe.throw(_("Year is required."))
		if not self.flags.via_app:
			frappe.throw(_("Use the Year Opening page, so the change and its reason are recorded."))
		if sorted(r.fund for r in self.funds) != sorted(fin.FUNDS):
			frappe.throw(_("Year Opening needs exactly one line for each fund."))
		for r in self.funds:
			r.amount = flt(flt(r.cash) + flt(r.cashless), 2)
		general = next(r for r in self.funds if r.fund == "General")
		# Nothing counted is not the same as a shortage
		self.cash_discrepancy = flt(flt(self.general_cash_counted) - flt(general.cash), 2) if self.general_cash_counted else 0
		self.gcash_discrepancy = flt(flt(self.gcash_counted) - sum(flt(r.cashless) for r in self.funds), 2) if self.gcash_counted else 0

	def on_trash(self):
		if self.status == "Confirmed":
			frappe.throw(_("A confirmed Year Opening cannot be deleted. Reopen it first."))
