import unittest

import frappe

from church_management.api.music_team import _suggest_members
from church_management.church_management.doctype.music_team_registration.music_team_registration import (
	clean_envelope,
)


class TestCleanEnvelope(unittest.TestCase):
	def test_only_digits_and_trailing_a_are_kept(self):
		cases = {
			"80": "80", "#80": "80", " # 80 ": "80", "No. 80": "80", "0080": "80",
			"101A": "101A", "101a": "101A", "#101-a": "101A", "9 A": "9A",
			"80B": "80", "80 and 81": "80",
			"": "", None: "", "A": "", "none": "", "N/A": "", "MT-0007": "", "OLD-32": "",
			100: "100", "110": "110",
		}
		for raw, expected in cases.items():
			with self.subTest(raw=raw):
				self.assertEqual(clean_envelope(raw), expected)


class TestSuggestMembers(unittest.TestCase):
	"""Sign-ups without a usable envelope number should point to the church record."""

	def member(self, name, firstname, lastname=None, nickname=None, on_team=0, has_login=0):
		return frappe._dict(
			name=name, envelope_number=name, firstname=firstname, lastname=lastname,
			nickname=nickname, on_team=on_team, has_login=has_login,
		)

	def suggest(self, first, last, *members, nickname=None):
		reg = {"first_name": first, "last_name": last, "nickname": nickname}
		return [(m["name"], m["same_name"]) for m in _suggest_members(reg, members)]

	def test_same_name_is_found_outside_the_music_team(self):
		self.assertEqual(self.suggest("Pat", "Sample", self.member("500", "Pat", "Sample")), [("500", True)])

	def test_short_forms_accents_nicknames_and_typos(self):
		for first, last, nick, rec in (
			("Patricia", "Sample", None, self.member("500", "Pat", "Sample")),
			("PAT", "de la peña", None, self.member("500", "Pat Lee", "Dela Pena")),
			("Patricia", "Sample", "Trixie", self.member("500", "Trixie", "Sample")),
			("Pat", "Samplle", None, self.member("500", "Pat/Lou", "Sample")),
			("Pat", "Sample", None, self.member("500", "Pat")),
		):
			with self.subTest(first=first, last=last):
				self.assertEqual(self.suggest(first, last, rec, nickname=nick), [("500", True)])

	def test_relatives_and_namesakes_only_count_on_the_music_team(self):
		for rec in (("Lou", "Sample"), ("Pat", "Other")):
			self.assertEqual(self.suggest("Pat", "Sample", self.member("500", *rec)), [])
			self.assertEqual(self.suggest("Pat", "Sample", self.member("500", *rec, on_team=1)), [("500", False)])
			self.assertEqual(self.suggest("Pat", "Sample", self.member("500", *rec, on_team=1, has_login=1)), [])

	def test_same_name_comes_first_and_shows_even_with_a_login(self):
		got = self.suggest(
			"Pat", "Sample", self.member("400", "Pat", "Other", on_team=1),
			self.member("500", "Pat", "Sample", has_login=1),
		)
		self.assertEqual(got, [("500", True), ("400", False)])

	def test_unclaimed_placeholders_are_left_to_placeholder_matches(self):
		self.assertEqual(self.suggest("Pat", "Sample", self.member("MT-0100", "Pat", on_team=1)), [])
