# Copyright (c) 2022, Frappe Technologies Pvt. Ltd. and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

from church_management.church_management import member_log


class ChurchMember(Document):
	def before_insert(self):
		self.record_id = None  # never taken from a copy or an import

	def validate(self):
		before = self.get_doc_before_save()
		if before and before.record_id:
			self.record_id = before.record_id  # permanent: the change history hangs on it
		self.record_id = self.record_id or frappe.generate_hash(length=12)
		self.validate_music_role_preference()

	def after_insert(self):
		member_log.on_create(self)

	def on_update(self):
		member_log.on_edit(self)

	def after_rename(self, old, new, merge=False):
		member_log.on_rename(self, old, new, merge)

	def on_trash(self):
		member_log.on_delete(self)

	def validate_music_role_preference(self):
		music_tags = {r.music_team_tag for r in (self.music_team_tag or [])}

		seen = set()
		for row in (self.music_role_preference or []):
			if row.music_team_tag in seen:
				frappe.throw(f"Duplicate Music Team Tag '{row.music_team_tag}' in Music Role Preference.")
			seen.add(row.music_team_tag)

			if row.music_team_tag not in music_tags:
				frappe.throw(
					f"Music Team Tag '{row.music_team_tag}' in Music Role Preference "
					"is not in the member's Music Team Tags."
				)
