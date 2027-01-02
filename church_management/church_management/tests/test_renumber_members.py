"""Tests for the yearly renumbering: circles, retired numbers and giving.

Every test is rolled back.

Run: bench --site <test site> run-tests --module church_management.church_management.tests.test_renumber_members
"""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from church_management.church_management import renumber_members as r
from church_management.church_management.doctype.collection.collection import number_sorter


class TestRenumberMembers(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for dt in ("Envelope Assignment", "Envelope Request", "Church Member", *r.GIVING):
			frappe.db.delete(dt)
		self.ids = {}
		for n in ("1", "2", "3", "9A"):
			self.ids[n] = frappe.get_doc({"doctype": "Church Member", "envelope_number": n, "firstname": f"Was{n}", "lastname": "Testcase"}).insert().record_id
		for number, old in ((1, "2"), (2, "1"), (3, "9A"), (4, None)):  # 1 and 2 swap; 3 retires
			frappe.get_doc({"doctype": "Envelope Assignment", "number": number, "first_name": f"Was{old}", "last_name": "Testcase", "old_number": old, "member": old}).insert()
		for i, n in enumerate(self.ids, 1):  # everyone's giving is a different amount
			frappe.get_doc({"doctype": "Tithes Collection", "parent": "_Test", "parenttype": "Collection", "parentfield": "tithes_collection", "number": n, "amount": i * 100}).db_insert()
		p = patch.object(frappe.db, "commit")
		p.start()
		self.addCleanup(p.stop)

	def tearDown(self):
		frappe.db.rollback()

	def now(self, old):
		return frappe.db.get_value("Church Member", {"record_id": self.ids[old]}, "name")

	def test_dry_run_changes_nothing(self):
		r.run()
		self.assertEqual([self.now(n) for n in self.ids], list(self.ids))

	def test_everyone_gets_their_number(self):
		frappe.get_doc({"doctype": "Envelope Request", "first_name": "Newly", "last_name": "Testcase", "gender": "Male", "birthday": "1990-01-01", "status": "Done", "number_given": 5}).insert()
		r.run(apply=1)
		self.assertEqual({n: self.now(n) for n in self.ids}, {"1": "2", "2": "1", "3": "OLD-3", "9A": "3"})
		tithes = dict(frappe.get_all("Tithes Collection", fields=["number", "amount"], as_list=True))
		self.assertEqual(tithes, {"2": 100, "1": 200, "OLD-3": 300, "3": 400})
		self.assertEqual(frappe.db.get_value("Church Member", "5", "firstname"), "Newly")
		self.assertEqual(frappe.db.get_value("Envelope Assignment", "4", "member"), "4")
		edits = frappe.get_all("Church Member Log", filters={"source": r.SOURCE, "action": "Edited"}, pluck="summary")
		self.assertEqual(len(edits), 4)
		self.assertIn("Envelope number: 3 → OLD-3", edits)
		self.assertTrue(r.build_plan()[2])  # a second run is refused

	def test_a_mismatch_undoes_everything(self):
		with patch.object(r, "giving", side_effect=[{"a": 1}, {"a": 2}]), patch.object(frappe.db, "rollback") as undo:
			self.assertRaises(frappe.ValidationError, r.run, 1)
			undo.assert_called_once()

	def test_member_added_later_stops_the_run(self):
		frappe.get_doc({"doctype": "Church Member", "envelope_number": "50", "firstname": "Late"}).insert()
		r.run(apply=1)
		self.assertEqual(self.now("1"), "1")

	def test_old_numbers_sort_last(self):
		rows = [{"number": n, "amount": 1} for n in ("OLD-32", "10", "9A", None, "9")]
		self.assertEqual([x["number"] for x in number_sorter(rows)], ["9", "9A", "10", None, "OLD-32"])
