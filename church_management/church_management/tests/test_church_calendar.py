"""Tests for the church calendar: activities without a date, what the public
and signed-in accounts see, who may change the calendar, and its audit log.

Everything is built in the year 2099 so it never mixes with real data, and
every test is rolled back.

Run: bench --site <test site> run-tests --module church_management.church_management.tests.test_church_calendar
"""
import json
from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from openpyxl import load_workbook

from church_management import public_events
from church_management.api import calendar_export, calendar_log as log_api, church_calendar as api, gpoa as gpoa_api
from church_management.api import permissions as perms

YEAR = 2099
DEPT = "_Test Calendar Dept"
PRIVATE = ("budget", "notes", "details", "transport_needed", "headcount", "sponsored", "sponsored_by",
	"pledged_amount", "pastor_approval", "approval_remarks", "gpoa", "regular_activity")


def signed_in_as(*roles):
	return patch.object(perms, "_roles", lambda user=None: set(roles))


class TestChurchCalendar(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		if not frappe.db.exists("Department Name", DEPT):
			d = frappe.new_doc("Department Name")
			d.update({f.fieldname: DEPT for f in d.meta.fields if f.fieldtype == "Data" and f.reqd})
			d.insert(ignore_permissions=True, set_name=DEPT)
		self.gpoa = frappe.get_doc({"doctype": "GPOA", "year": YEAR, "status": "Planning"}).insert().name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def save(self, **data):
		return api.save_activity(json.dumps({
			"title": "Retreat", "department": DEPT, "status": "Proposed", "all_day": 1, "is_public": 1,
			"service_relation": "Separate from worship service", "budget": 5000, "notes": "private note",
			"details": "private details", "transport_needed": 1, "headcount": 30, **data,
		}))

	def publish(self):
		gpoa_api.set_published(self.gpoa, 1)

	def calendar(self, **kw):
		return api.get_calendar(f"{YEAR}-01-01", f"{YEAR}-12-31", **kw)

	def logs(self, name):
		return frappe.get_all("Church Activity Log", filters={"activity": name}, fields=["*"], order_by="creation asc")

	# ---- no date yet

	def test_undated_activity_belongs_to_its_year(self):
		a = self.save(start_date="", year=YEAR, start_time="09:00", end_time="10:00", all_day=0)
		self.assertIsNone(a["start_date"])
		self.assertIsNone(a["end_date"])
		self.assertIsNone(a["start_time"])
		self.assertEqual(a["gpoa"], self.gpoa)
		self.assertEqual(a["conflicts"] if "conflicts" in a else [], [])
		view = self.calendar()
		self.assertEqual([x["name"] for x in view["undated"]], [a["name"]])
		self.assertNotIn(a["name"], [x["name"] for x in view["activities"]])
		other = api.get_calendar("2098-01-01", "2098-12-31")
		self.assertEqual(other["undated"], [])
		self.assertEqual(other["activities"], [])

	def test_undated_needs_a_year_and_cannot_be_done(self):
		self.assertRaises(frappe.ValidationError, self.save, start_date="")
		self.assertRaises(frappe.ValidationError, self.save, start_date="", year=2098)
		self.assertRaises(frappe.ValidationError, self.save, start_date="", year=YEAR, status="Done")

	def test_undated_can_be_dated_and_back(self):
		a = self.save(start_date="", year=YEAR)
		b = self.save(name=a["name"], start_date=f"{YEAR}-05-02", end_date=f"{YEAR}-05-02")
		self.assertEqual(b["start_date"], f"{YEAR}-05-02")
		self.assertEqual(self.calendar()["undated"], [])
		c = self.save(name=a["name"], start_date="", end_date=f"{YEAR}-05-02", year=YEAR)
		self.assertIsNone(c["end_date"])
		self.assertEqual(self.logs(a["name"])[-1].summary, "Date: Sat, May 2, 2099 → No date yet\nTime: All day → blank")

	def test_date_from_a_regular_activity_keeps_a_date(self):
		res = gpoa_api.save_regular(json.dumps({
			"gpoa": self.gpoa, "department": DEPT, "description": "Fellowship", "frequency": "Quarterly", "weekday": "Tuesday",
			"weeks_of_month": "1", "start_month": 1, "active": 1, "on_calendar": 1, "all_day": 1, "budget_per_occurrence": 100,
		}))
		self.assertEqual(res["sync"]["created"], 4)
		name = frappe.get_all("Church Activity", filters={"regular_activity": res["row"]["name"]}, pluck="name")[0]
		self.assertRaises(frappe.ValidationError, self.save, name=name, start_date="", year=YEAR)

	def test_undated_in_reports(self):
		self.save(start_date="", year=YEAR, title="Someday")
		self.save(start_date=f"{YEAR}-05-05", title="Dated")
		rows = [r for d in gpoa_api.get_budget_report(YEAR)["rows"] for r in d["event_rows"]]
		self.assertEqual({r["title"]: r["start_date"] for r in rows}, {"Someday": None, "Dated": f"{YEAR}-05-05"})
		wb = load_workbook(BytesIO(calendar_export.build_workbook(YEAR)))
		events = [(r[0], r[4]) for r in wb["Events"].iter_rows(min_row=5, values_only=True)]
		self.assertEqual(events[-1], ("No date yet", "Someday"))
		self.assertEqual([r[1] for r in wb["Summary"].iter_rows(min_row=5, values_only=True) if r[0] == "No date yet"], [1])
		self.assertEqual(len(gpoa_api.get_gpoa(YEAR)["activities"]), 2)

	# ---- who sees what

	def test_public_sees_published_high_level_details_only(self):
		self.save(start_date=f"{YEAR}-05-05", title="Tentative one")
		self.save(start_date=f"{YEAR}-05-06", title="Firm one", status="Confirmed")
		self.save(start_date="", year=YEAR, title="Someday")
		self.save(start_date=f"{YEAR}-05-07", title="Hidden", is_public=0)
		self.save(start_date=f"{YEAR}-05-08", title="Cancelled", status="Cancelled")
		frappe.set_user("Guest")
		view = self.calendar()
		self.assertEqual((view["activities"], view["undated"]), ([], []))
		frappe.set_user("Administrator")
		self.publish()
		self.assertEqual(
			gpoa_api.public_summary(self.gpoa), {"shown": 2, "hidden": 1, "proposed": 1, "undated": 1})
		preview = self.calendar(public=1)
		frappe.set_user("Guest")
		view = self.calendar()
		self.assertEqual(view, preview)
		self.assertFalse(view["can_edit"] or view["planner"] or view["signed_in"] or view["can_see_log"])
		self.assertEqual({a["title"]: a["status"] for a in view["activities"]}, {"Tentative one": "Proposed", "Firm one": "Confirmed"})
		self.assertEqual(view["undated"], [])  # hidden until it has a date
		for a in view["activities"]:
			self.assertEqual(a["department"], DEPT)
			for f in PRIVATE:
				self.assertNotIn(f, a)

	def test_plain_account_reads_everything_of_published_years(self):
		self.save(start_date=f"{YEAR}-05-05")
		with signed_in_as("Music Team Member"), patch.object(perms, "donation_departments", lambda user=None: []):
			self.assertEqual(self.calendar()["activities"], [])
		self.publish()
		with signed_in_as("Music Team Member"), patch.object(perms, "donation_departments", lambda user=None: []):
			view = self.calendar()
			self.assertFalse(view["planner"] or view["can_edit"] or view["can_see_log"])
			a = view["activities"][0]
			self.assertEqual((a["budget"], a["notes"], a["transport_needed"], a["can_edit"]), (5000, "private note", 1, False))
			self.assertRaises(frappe.PermissionError, log_api.search)

	def test_only_the_administrator_changes_the_calendar(self):
		a = self.save(start_date=f"{YEAR}-05-05")
		for role in ("Finance Team", "Pastor", "Donation Editor"):
			with signed_in_as(role), patch.object(perms, "donation_departments", lambda user=None: [DEPT, "Pasig Admin"]):
				self.assertRaises(frappe.PermissionError, self.save, start_date=f"{YEAR}-05-06")
				self.assertRaises(frappe.PermissionError, self.save, name=a["name"], title="Changed")
				self.assertRaises(frappe.PermissionError, api.delete_activity, a["name"])
				self.assertRaises(frappe.PermissionError, gpoa_api.save_regular, json.dumps({"gpoa": self.gpoa, "department": DEPT}))
				self.assertRaises(frappe.PermissionError, gpoa_api.generate_dates, self.gpoa)
				self.assertRaises(frappe.PermissionError, gpoa_api.delete_regular, "x")
				self.assertFalse(self.calendar()["activities"][0]["can_edit"])
				self.assertEqual(log_api.search(activity=a["name"])["rows"][0]["action"], "Created")
		for dt in ("Church Activity", "GPOA Regular Activity"):
			for p in frappe.get_meta(dt).permissions:
				if p.role != "System Manager":
					self.assertFalse(p.write or p.create or p.delete, (dt, p.role))

	# ---- audit log

	def test_log_records_create_edit_delete(self):
		a = self.save(start_date=f"{YEAR}-05-05", end_date=f"{YEAR}-05-05")
		self.save(name=a["name"], start_date=f"{YEAR}-05-06", end_date=f"{YEAR}-05-07", budget=7500)
		self.save(name=a["name"], start_date=f"{YEAR}-05-06", end_date=f"{YEAR}-05-07", budget=7500)  # nothing changed
		api.delete_activity(a["name"])
		logs = self.logs(a["name"])
		self.assertEqual([x.action for x in logs], ["Created", "Edited", "Deleted"])
		self.assertTrue(all(x.user == "Administrator" and x.timestamp and x.year == YEAR for x in logs))
		self.assertEqual({c["label"]: (c["from"], c["to"]) for c in json.loads(logs[1].changes)}, {
			"Date": ("Tue, May 5, 2099", "Wed, May 6, 2099 – Thu, May 7, 2099"),
			"Budget": ("₱5,000.00", "₱7,500.00"),
		})
		self.assertIn("Notes: private note", logs[2].summary)
		found = log_api.search(text="Retreat", year=YEAR)["rows"]
		self.assertEqual(len(found), 3)
		self.assertFalse(found[0]["exists"])

	def test_regular_activity_changes_share_a_batch(self):
		rule = {"gpoa": self.gpoa, "department": DEPT, "description": "Fellowship", "frequency": "Quarterly", "weekday": "Tuesday",
			"weeks_of_month": "1", "start_month": 1, "active": 1, "on_calendar": 1, "all_day": 1}
		name = gpoa_api.save_regular(json.dumps(rule))["row"]["name"]
		gpoa_api.save_regular(json.dumps({**rule, "name": name, "budget_per_occurrence": 250}))
		gpoa_api.delete_regular(name)
		rows = log_api.search(year=YEAR)["rows"]
		self.assertEqual({(r["action"], r["source"]) for r in rows}, {
			("Created", "Regular activity: Fellowship"), ("Edited", "Regular activity: Fellowship"),
			("Deleted", "Regular activity deleted: Fellowship")})
		self.assertEqual((len(rows), len({r["batch"] for r in rows})), (12, 3))

	def test_log_cannot_be_changed(self):
		a = self.save(start_date=f"{YEAR}-05-05")
		entry = frappe.get_doc("Church Activity Log", self.logs(a["name"])[0].name)
		entry.summary = "tampered"
		self.assertRaises(frappe.PermissionError, entry.save)
		self.assertRaises(frappe.PermissionError, entry.delete)

	# ---- home page

	def home(self, day):
		# Only this test's year, whatever else is published on the site.
		frappe.db.set_value("GPOA", {"name": ["!=", self.gpoa]}, "calendar_published", 0)
		return public_events.home(f"{YEAR}-{day}")

	def test_home_page_shows_public_events_only(self):
		self.save(start_date=f"{YEAR}-05-05", end_date=f"{YEAR}-05-06", title="Camp & Outing")
		self.save(start_date="", year=YEAR, title="Someday", status="Confirmed")
		self.save(start_date=f"{YEAR}-05-07", title="Hidden", is_public=0)
		self.publish()
		h = self.home("05-01")
		self.assertEqual([(e["title"], e["tentative"]) for d in h["month"]["days"] for e in d["events"]], [("Camp & Outing", True)])
		self.assertNotIn("Someday", json.dumps(h, default=str))
		self.assertNotIn("private", json.dumps(h, default=str))
		self.assertEqual(self.home("05-06")["next"]["countdown"], "Happening now")
		self.assertIsNone(self.home("06-01"))  # only the undated one is left

	def test_home_page_section_follows_the_date(self):
		self.save(start_date=f"{YEAR}-05-05", title="Outing")
		self.assertIsNone(self.home("05-01"))  # not published
		self.publish()
		self.save(start_date=f"{YEAR}-05-05", title="Anniversary", department="Pasig General")
		self.save(start_date=f"{YEAR}-05-12", title="A week later")
		self.save(start_date=f"{YEAR}-05-20", title="Later in May")
		self.save(start_date=f"{YEAR}-07-02", title="July event")
		self.save(start_date=f"{YEAR}-08-04", title="August event")

		h = self.home("05-03")
		self.assertEqual((h["next"]["title"], h["next"]["countdown"]), ("Anniversary", "In 2 days"))
		self.assertEqual([e["title"] for e in h["next"]["also"]], ["Outing"])
		self.assertEqual([e["title"] for d in h["week"]["days"] for e in d["events"]], ["A week later"])
		self.assertEqual((h["month"]["name"], h["month"]["count"]), ("May", 4))
		self.assertEqual([m["name"] for m in h["upcoming"]], ["July"])  # June is empty, August is too far
		self.assertNotIn("private", json.dumps(h, default=str))

		self.assertEqual(self.home("05-05")["next"]["countdown"], "Today")
		self.assertEqual(self.home("05-04")["next"]["countdown"], "Tomorrow")
		h = self.home("05-21")  # nothing left in May: on to July
		self.assertEqual((h["next"]["title"], h["month"]["name"]), ("July event", "July"))
		self.assertEqual([m["name"] for m in h["upcoming"]], ["August"])
		self.assertIsNone(self.home("08-05"))

	def test_home_page_lists_regular_dates_except_weekly_ones(self):
		rule = {"gpoa": self.gpoa, "department": DEPT, "weekday": "Tuesday", "start_month": 1, "active": 1, "on_calendar": 1, "all_day": 1}
		gpoa_api.save_regular(json.dumps({**rule, "description": "Fellowship", "frequency": "Quarterly", "weeks_of_month": "1"}))
		weekly = gpoa_api.save_regular(json.dumps({**rule, "description": "Class", "frequency": "Weekly"}))["row"]["name"]
		first = frappe.get_all("Church Activity", filters={"regular_activity": weekly}, pluck="name", order_by="start_date asc", limit=1)[0]
		self.save(name=first, title="Class Party", start_date=str(frappe.db.get_value("Church Activity", first, "start_date")))
		self.publish()
		h = self.home("01-01")
		titles = [e["title"] for d in h["month"]["days"] for e in d["events"]]
		self.assertCountEqual(titles, ["Class Party", "Fellowship"])
		self.assertEqual([w["title"] for w in h["weekly"]], ["Class"])
		self.assertEqual([(m["name"], m["count"]) for m in self.home("02-01")["upcoming"]], [])  # April is in focus, July too far
		self.assertEqual(self.home("02-01")["month"]["name"], "April")
