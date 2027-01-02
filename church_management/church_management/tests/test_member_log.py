"""Tests for the member audit log: every way a church member can change leaves
an entry, and a member's history follows them, not their envelope number.

Every test is rolled back.

Run: bench --site <test site> run-tests --module church_management.church_management.tests.test_member_log
"""
import json
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from church_management.api import member as api, member_log as log_api, music_schedule, music_team
from church_management.api import permissions as perms
from church_management.church_management import member_log


class TestMemberLog(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.a = self.add("T-901", "Ana", "Testcase")
		self.b = self.add("T-902", "Ben", "Testcase")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def add(self, number, first, last, **data):
		return self.rid(api.save_member(json.dumps({"envelope_number": number, "firstname": first, "lastname": last, **data}))["name"])

	def rid(self, name):
		return frappe.db.get_value("Church Member", name, "record_id")

	def number(self, rid):
		return frappe.db.get_value("Church Member", {"record_id": rid}, ["name", "envelope_number"])

	def logs(self, rid):
		return frappe.get_all("Church Member Log", filters={"record_id": rid}, fields=["*"], order_by="creation asc")

	def changes(self, rid):
		"""{field: (from, to)} of every edit, oldest first."""
		return [{c["field"]: (c["from"], c["to"]) for c in json.loads(r.changes)} for r in self.logs(rid) if r.action == "Edited"]

	def test_created_entry_holds_the_details(self):
		(entry,) = self.logs(self.a)
		self.assertEqual((entry.action, entry.user, entry.member_name, entry.envelope_number), ("Created", "Administrator", "Ana Testcase", "T-901"))
		self.assertIn("First name: blank → Ana", entry.summary)

	def test_members_page_edit(self):
		save = {"name": "T-901", "envelope_number": "T-901", "firstname": "Ana", "lastname": "Married", "birthday": "1990-02-03", "contact_number": "0917"}
		api.save_member(json.dumps(save))
		api.save_member(json.dumps(save))  # nothing changed: no entry
		self.assertEqual(self.changes(self.a), [{"lastname": ("Testcase", "Married"), "birthday": ("", "Feb 3, 1990"), "contact_number": ("", "0917")}])

	def test_number_change_is_logged_once(self):
		api.save_member(json.dumps({"name": "T-901", "envelope_number": "T-905", "firstname": "Ana", "lastname": "Testcase"}))
		self.assertEqual(self.number(self.a), ("T-905", "T-905"))
		self.assertEqual(self.changes(self.a), [{"envelope_number": ("T-901", "T-905")}])

	def test_desk_rename_is_logged(self):
		frappe.rename_doc("Church Member", "T-901", "T-905")
		self.assertEqual(self.number(self.a), ("T-905", "T-905"))
		self.assertEqual(self.changes(self.a), [{"envelope_number": ("T-901", "T-905")}])

	def test_swapped_numbers_keep_each_history_apart(self):
		new = {"T-901": "T-902", "T-902": "T-901"}
		with member_log.through("New numbers"):
			for old, number in new.items():
				doc = frappe.get_doc("Church Member", old)
				doc.envelope_number = number
				doc.save()
			for old in new:
				frappe.rename_doc("Church Member", old, f"TMP-{old}")
			for old, number in new.items():
				frappe.rename_doc("Church Member", f"TMP-{old}", number)
		self.assertEqual((self.number(self.a), self.number(self.b)), (("T-902", "T-902"), ("T-901", "T-901")))
		self.assertEqual(self.changes(self.a), [{"envelope_number": ("T-901", "T-902")}])
		self.assertEqual(self.changes(self.b), [{"envelope_number": ("T-902", "T-901")}])
		self.assertEqual({r.member_name for r in self.logs(self.a)}, {"Ana Testcase"})
		rows = log_api.search(text="New numbers", numbers_only=1)["rows"]
		self.assertEqual((len(rows), len({r["batch"] for r in rows})), (2, 1))
		self.assertEqual({r["member_name"]: r["number_now"] for r in rows}, {"Ana Testcase": "T-902", "Ben Testcase": "T-901"})

	def test_music_pages_are_logged(self):
		role = frappe.get_all("Music Team Tag", filters={"name": ["!=", perms.LEAD_ROLE]}, pluck="name", limit=1)[0]
		music_schedule.update_music_member("T-901", json.dumps({"roles": [role], "preferred": role}))
		self.no_commit()
		with patch.object(music_team, "_resolve_my_member", return_value=("Administrator", "T-901")):
			music_team.update_my_music_profile(json.dumps({"nickname": "Annie"}))
		roles, nick = self.changes(self.a)
		self.assertEqual(roles["roles"], ("", f"{role} (skill 3, preferred)"))
		self.assertEqual(nick, {"nickname": ("", "Annie")})

	def no_commit(self):
		p = patch.object(frappe.db, "commit")
		p.start()
		self.addCleanup(p.stop)


	def test_merge_and_delete(self):
		mt = self.add("MT-9901", "Benny", "Placeholder", contact_number="0918")
		music_schedule.merge_music_member("MT-9901", "T-902")
		self.assertEqual(self.logs(mt)[-1].action, "Deleted")
		self.assertEqual(self.logs(mt)[-1].source, "Merged music placeholder MT-9901 into T-902")
		self.assertEqual(self.changes(self.b), [{"contact_number": ("", "0918")}])

	def test_permanent_id_and_log_cannot_be_changed(self):
		doc = frappe.get_doc("Church Member", "T-901")
		doc.record_id = "someone-else"
		doc.save()
		self.assertEqual(self.rid("T-901"), self.a)
		entry = frappe.get_doc("Church Member Log", self.logs(self.a)[0].name)
		entry.summary = "tampered"
		self.assertRaises(frappe.PermissionError, entry.save)
		self.assertRaises(frappe.PermissionError, entry.delete)
		self.assertRaises(frappe.PermissionError, frappe.get_doc({"doctype": "Church Member Log", "member_name": "Fake"}).insert)

	def test_finance_only(self):
		with patch.object(perms, "_roles", lambda user=None: {"Music Team Leader"}):
			frappe.set_user("Guest")
			self.assertRaises(frappe.PermissionError, log_api.search)
			self.assertRaises(frappe.PermissionError, log_api.options)
