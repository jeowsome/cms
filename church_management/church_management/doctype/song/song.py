# Copyright (c) 2026, Jeomar Bayoguina and contributors
# For license information, please see license.txt
"""A song in the music team's library: lyrics with inline chords (ChordPro
subset, see church_management/chordpro.py), language, original key and
reusable tags. Practice views transpose the chart per instrument."""
import secrets

import frappe
from frappe import _
from frappe.model.document import Document

from church_management.chordpro import lyrics_only, normalize_key


class Song(Document):
	def validate(self):
		self.title = (self.title or "").strip()
		if not self.title:
			frappe.throw(_("Title is required."))
		if self.song_key:
			key = normalize_key(self.song_key)
			if not key:
				frappe.throw(_("{0} is not a key. Use a note like G, Bb or F#m.").format(self.song_key))
			self.song_key = key
		seen = set()
		for row in list(self.tags or []):
			if row.tag in seen:
				self.remove(row)
			seen.add(row.tag)
		self.lyrics_index = lyrics_only(self.chart)
		if self.share_enabled and not self.share_token:
			self.share_token = secrets.token_urlsafe(16)
