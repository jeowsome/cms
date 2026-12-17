# Copyright (c) 2025, Jeomar Bayoguina and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import make_autoname
from frappe.utils import flt, getdate, nowdate


class WhiteGift(Document):
	"""One White Gift count: envelopes per birth month (cash or cashless),
	gifts given as items, and the denomination tally of the cash.

	A year can have several counts (late envelopes); every submitted one adds to
	that year's White Gift, which funds the next year's White Gift Projects."""

	def autoname(self):
		year = getdate(self.collection_date or nowdate()).year
		self.name = make_autoname(f"WG-{year}-.##", doc=self)

	def validate(self):
		if not self.collection_date:
			self.collection_date = getdate(self.year_recorded) if self.year_recorded else nowdate()
		self.collection_year = getdate(self.collection_date).year
		self.year_recorded = self.collection_date
		self.calculate_totals()
		self.calculate_tally_total()
		self.difference = flt(self.tally_total) - flt(self.total_cash)

	def calculate_totals(self):
		cash = cashless = 0
		for row in self.get("white_gift_entry"):
			if not row.month:
				frappe.throw(_("Row {0}: choose the birth month on the envelope.").format(row.idx))
			if flt(row.amount) < 0:
				frappe.throw(_("Row {0}: the amount cannot be negative.").format(row.idx))
			row.mode = row.mode or "Cash"
			if row.mode == "Cashless":
				cashless += flt(row.amount)
			else:
				cash += flt(row.amount)
		self.total_cash = cash
		self.total_cashless = cashless
		self.total = cash + cashless
		self.envelope_count = len(self.get("white_gift_entry"))
		self.items_value = sum(flt(r.estimated_value) for r in self.get("other_items"))

	def calculate_tally_total(self):
		# ₱20 has a coin variant counted in quantity_coins (same as Collection)
		tally_total = 0
		for row in self.get("collection_tally"):
			row.total = flt(row.denomination) * (flt(row.quantity) + flt(row.quantity_coins))
			tally_total += row.total
		self.tally_total = tally_total

	def before_submit(self):
		if not self.total:
			frappe.throw(_("Nothing to submit: no envelope amounts were entered."))
		if round(flt(self.difference), 2) != 0:
			frappe.throw(_("The cash tally ({0}) must equal the cash total ({1}). Difference: {2}").format(
				frappe.format_value(self.tally_total, {"fieldtype": "Currency"}),
				frappe.format_value(self.total_cash, {"fieldtype": "Currency"}),
				frappe.format_value(self.difference, {"fieldtype": "Currency"}),
			))

	def on_submit(self):
		self.make_journal_entry()

	def on_cancel(self):
		# Reverse the books together with the count
		if self.journal_entry and frappe.db.get_value("Journal Entry", self.journal_entry, "docstatus") == 1:
			je = frappe.get_doc("Journal Entry", self.journal_entry)
			je.flags.ignore_permissions = True
			je.cancel()

	def make_journal_entry(self):
		settings = frappe.get_single("Church Management Settings")
		if not settings.white_gift_cash_account:
			frappe.throw(_("White Gift Cash Account is not set in Church Management Settings."))
		if self.total_cashless and not settings.white_gift_cashless_account:
			frappe.throw(_("White Gift Cashless Account is not set in Church Management Settings."))
		credit_acc = settings.white_gift_income_account or settings.default_income_account
		if not credit_acc:
			frappe.throw(_("White Gift Income Account is not set in Church Management Settings."))

		accounts = []
		if flt(self.total_cash) > 0:
			accounts.append({
				"account": settings.white_gift_cash_account,
				"debit_in_account_currency": flt(self.total_cash),
				"cost_center": settings.default_cost_center,
			})
		if flt(self.total_cashless) > 0:
			accounts.append({
				"account": settings.white_gift_cashless_account,
				"debit_in_account_currency": flt(self.total_cashless),
				"cost_center": settings.default_cost_center,
			})
		accounts.append({
			"account": credit_acc,
			"credit_in_account_currency": flt(self.total),
			"cost_center": settings.default_cost_center,
		})

		je = frappe.new_doc("Journal Entry")
		je.posting_date = self.collection_date
		je.voucher_type = "Journal Entry"
		je.company = frappe.db.get_single_value("Global Defaults", "default_company")
		je.user_remark = _("White Gift {0}").format(self.name)
		je.set("accounts", accounts)
		# Finance Team has no ERPNext Accounts role; the White Gift submit
		# permission is the gate (same as Collection).
		je.flags.ignore_permissions = True
		je.insert()
		je.submit()
		self.db_set("journal_entry", je.name)
