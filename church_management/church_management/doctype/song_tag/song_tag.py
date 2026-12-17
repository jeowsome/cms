# Copyright (c) 2026, Jeomar Bayoguina and contributors
# For license information, please see license.txt
import frappe
from frappe.model.document import Document


class SongTag(Document):
	def validate(self):
		self.tag_name = (self.tag_name or "").strip()
		if not self.tag_name:
			frappe.throw("Tag name is required.")
