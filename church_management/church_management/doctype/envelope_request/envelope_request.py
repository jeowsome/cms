# Copyright (c) 2027, Jeomar Bayoguina and contributors
# For license information, please see license.txt
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime, today


class EnvelopeRequest(Document):
	"""Sent from the public page by someone who couldn't find their name."""

	def before_insert(self):
		self.submitted_on = now_datetime()

	def validate(self):
		if not "1900-01-01" <= str(getdate(self.birthday)) <= today():
			frappe.throw(_("Please check the birthday."))
		if self.status == "Done" and not self.number_given:
			frappe.throw(_("Enter the envelope number before marking this as Done."))
		if self.status == "Done":
			other = frappe.db.get_value(
				"Envelope Request",
				{"status": "Done", "number_given": self.number_given, "name": ["!=", self.name or ""]},
				["first_name", "last_name"],
			)
			if other:
				frappe.throw(_("No. {0} was already given to {1}.").format(self.number_given, " ".join(other)))
		if not self.is_new() and (self.has_value_changed("status") or self.has_value_changed("number_given")):
			self.handled_by, self.handled_on = frappe.session.user, now_datetime()
