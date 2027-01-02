import re

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


def clean_envelope(value):
	"""Envelope number as stored on Church Member: digits, optionally followed by
	"A" ("#80" -> "80", "0101 - a" -> "101A"). Keep in step with cleanEnvelope()
	in frontend/src/utils/envelope.js."""
	text = str(value or "").strip().upper()
	if text.startswith(("MT", "OLD")):
		return ""  # a music-team placeholder or a retired number, not an envelope in use
	m = re.search(r"0*([0-9]+)(?:[\s-]*(A)(?![A-Z]))?", text)
	return m.group(1) + (m.group(2) or "") if m else ""


class MusicTeamRegistration(Document):
	def before_insert(self):
		if not self.submitted_on:
			self.submitted_on = now_datetime()
		if not self.status:
			self.status = "Pending"

	def validate(self):
		self.envelope_number = clean_envelope(self.envelope_number)

	def soft_match(self):
		"""Try to find a Church Member by envelope_number, then by email."""
		if self.envelope_number:
			match = frappe.db.get_value(
				"Church Member", {"envelope_number": self.envelope_number}, "name"
			)
			if match:
				return match
		if self.email:
			match = frappe.db.get_value(
				"Church Member", {"email_address": self.email}, "name"
			)
			if match:
				return match
		return None
