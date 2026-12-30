# Copyright (c) 2026, Jeomar Bayoguina and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import flt

# Requests left out of the planned totals.
NOT_COUNTED = ("Declined", "On Hold")


class GPOABudgetRequest(Document):
	def validate(self):
		self.billing = self.billing or "One-time"
		if self.billing == "Monthly":
			self.amount = flt(self.monthly_amount) * 12
		else:
			self.monthly_amount = 0
			if self.billing == "Actual bill":
				self.amount = 0
