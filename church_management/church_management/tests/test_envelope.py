"""Tests for the public envelope number search and its requests.

Every test is rolled back.

Run: bench --site <test site> run-tests --module church_management.church_management.tests.test_envelope
"""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from church_management.api import envelope as api
from church_management.api import permissions as perms

REQUEST = {"first_name": "Zenia", "last_name": "Testcase", "gender": "Female", "birthday": "1990-02-03"}


class TestEnvelope(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for number, first, last in ((9001, "Ma. Zoraida", "Dela Peñaranda"), (9002, "Zacarias", "Testcase")):
			frappe.get_doc({"doctype": "Envelope Assignment", "number": number, "first_name": first, "last_name": last, "old_number": f"{number}A"}).insert()
		frappe.set_user("Guest")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def numbers(self, name):
		return [r["number"] for r in api.find(name)["results"]]

	def send(self, **data):
		return api.send_request(**{**REQUEST, **data})

	def request(self):
		return frappe.get_last_doc("Envelope Request", {"last_name": "Testcase"})

	def test_finds_a_name_however_it_is_typed(self):
		for typed in ("zoraida", "Penaranda", "DELA PEÑARANDA", "delapenaranda", "peñaranda, zoraida", "ma zor"):
			self.assertEqual(self.numbers(typed), [9001], typed)

	def test_misspelled_name_is_offered(self):
		r = api.find("Zacaryas Testcase")
		self.assertTrue(r["close"])
		self.assertEqual(r["results"], [{"name": "Zacarias Testcase", "number": 9002}])

	def test_gives_only_names_and_numbers(self):
		self.assertEqual(set(api.find("zoraida")["results"][0]), {"name", "number"})
		self.assertRaises(frappe.ValidationError, api.find, "z.")
		self.assertLessEqual(len(api.find("mar")["results"]), api.MAX_RESULTS)

	def test_request_is_checked_and_kept_once(self):
		for bad in ({"first_name": " "}, {"last_name": ""}, {"gender": "x"}, {"birthday": ""}, {"birthday": "abc"}, {"birthday": "2999-01-01"}):
			self.assertRaises(frappe.ValidationError, self.send, **bad)
		before = frappe.db.count("Envelope Request")
		self.send(website="spam")
		self.send(last_envelope_number="#15 - a", member_since="2018")
		self.send()
		self.assertEqual(frappe.db.count("Envelope Request"), before + 1)
		doc = self.request()
		self.assertEqual((doc.status, doc.last_envelope_number, doc.member_since), ("New", "15A", "2018"))

	def test_guests_cannot_read_or_answer_requests(self):
		self.send()
		name = self.request().name
		self.assertRaises(frappe.PermissionError, api.get_requests)
		self.assertRaises(frappe.PermissionError, api.update_request, name, "Done", 9003)
		with patch.object(perms, "_roles", lambda user=None: {"Finance Team"}):
			self.assertRaises(frappe.PermissionError, api.get_requests)
		for doctype in ("Envelope Request", "Envelope Assignment"):
			self.assertFalse(frappe.has_permission(doctype, "read", user="Guest"))

	def test_done_request_is_found_by_name(self):
		self.send()
		name = self.request().name
		frappe.set_user("Administrator")
		self.assertRaises(frappe.ValidationError, api.update_request, name, "Done")
		api.update_request(name, "Checking")
		self.assertEqual(self.numbers("Zenia Testcase"), [])
		api.update_request(name, "Done", 9003, "New member")
		doc = self.request()
		self.assertEqual((doc.status, doc.number_given, doc.handled_by), ("Done", 9003, "Administrator"))
		self.assertEqual(self.numbers("Zenia Testcase"), [9003])
		self.assertEqual(api.get_requests()["next_number"], 9004)

	def test_one_number_is_not_given_twice(self):
		self.send()
		first = self.request().name
		self.send(first_name="Zorro")
		second = frappe.db.get_value("Envelope Request", {"first_name": "Zorro", "last_name": "Testcase"})
		frappe.set_user("Administrator")
		api.update_request(first, "Done", 9003)
		self.assertRaises(frappe.ValidationError, api.update_request, second, "Done", 9003)

	def test_likely_matches_for_administrators(self):
		self.send(first_name="Zacaria", last_envelope_number="9001a")
		frappe.set_user("Administrator")
		row = next(r for r in api.get_requests()["rows"] if r.last_name == "Testcase")
		self.assertEqual({m["number"] for m in row["matches"]}, {9001, 9002})
