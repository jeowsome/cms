import frappe
from frappe.model.document import Document


class MusicAttendanceLog(Document):
	def validate(self):
		if self.member and not self.member_name:
			first = frappe.db.get_value("Church Member", self.member, "firstname") or ""
			last = frappe.db.get_value("Church Member", self.member, "lastname") or ""
			self.member_name = (first + " " + last).strip() or self.member
