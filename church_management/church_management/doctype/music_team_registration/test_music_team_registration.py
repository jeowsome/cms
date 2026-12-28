import unittest

from church_management.church_management.doctype.music_team_registration.music_team_registration import (
	clean_envelope,
)


class TestCleanEnvelope(unittest.TestCase):
	def test_only_digits_and_trailing_a_are_kept(self):
		cases = {
			"80": "80", "#80": "80", " # 80 ": "80", "No. 80": "80", "0080": "80",
			"101A": "101A", "101a": "101A", "#101-a": "101A", "9 A": "9A",
			"80B": "80", "80 and 81": "80",
			"": "", None: "", "A": "", "none": "", "N/A": "", "MT-0007": "",
			100: "100", "110": "110",
		}
		for raw, expected in cases.items():
			with self.subTest(raw=raw):
				self.assertEqual(clean_envelope(raw), expected)
