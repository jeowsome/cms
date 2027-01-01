# Copyright (c) 2026, Jeomar Bayoguina and contributors
# For license information, please see license.txt
"""Ordered songs for one service (a date, morning or evening), each with the key the team will play
it in. Members open it straight into practice mode."""
import secrets

import frappe
from frappe import _
from frappe.model.document import Document

from church_management.chordpro import normalize_key


class WorshipSetlist(Document):
	def validate(self):
		other = frappe.db.get_value(
			"Worship Setlist",
			{"service_date": self.service_date, "service_time": self.service_time, "name": ["!=", self.name or ""]},
		)
		if other:
			frappe.throw(_("There is already a setlist for {0} {1}: {2}.").format(self.service_date, self.service_time, other))
		for row in self.items or []:
			if row.song_key:
				key = normalize_key(row.song_key)
				if not key:
					frappe.throw(_("Row {0}: {1} is not a key.").format(row.idx, row.song_key))
				row.song_key = key
		if self.share_enabled and not self.share_token:
			self.share_token = secrets.token_urlsafe(16)
