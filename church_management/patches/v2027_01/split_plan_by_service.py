"""The morning and evening services get their own songs, practice and notes.
Until now a Sunday had one of each, shared by both, so start both services with
what it had: nothing disappears, and each worship leader edits their own."""
import json
import re

import frappe

PLAN_FIELDS = ("songs", "worship_leader_notes", "practice_datetime", "practice_location")
CALENDAR_KEY = "music_calendar_events"


def execute():
	copy_plans()
	split_setlists()
	rename_saved_practices()


def copy_plans():
	for f in PLAN_FIELDS:
		frappe.db.sql(
			f"""update `tabSunday Service Info` set `evening_{f}` = `{f}`
			where parentfield = 'sundays' and `evening_{f}` is null and `{f}` is not null"""
		)


def split_setlists():
	"""The existing list becomes the morning's (its links keep working); the evening gets a copy."""
	frappe.db.sql("update `tabWorship Setlist` set service_time = 'Morning' where ifnull(service_time, '') = ''")
	for name in frappe.get_all("Worship Setlist", filters={"service_time": "Morning"}, pluck="name"):
		old = frappe.get_doc("Worship Setlist", name)
		if frappe.db.exists("Worship Setlist", {"service_date": old.service_date, "service_time": "Evening"}):
			continue
		new = frappe.new_doc("Worship Setlist")
		new.update({"service_date": old.service_date, "service_time": "Evening", "title": old.title})
		for it in old.items:
			new.append("items", {f: it.get(f) for f in ("song", "song_key", "section", "notes")})
		new.insert(ignore_permissions=True)


def rename_saved_practices():
	"""In the phone calendars of those serving only in the evening, the practice is the evening's."""
	for row in frappe.get_all("DefaultValue", filters={"defkey": CALENDAR_KEY}, fields=["name", "parent", "defvalue"]):
		saved = json.loads(row.defvalue or "{}")
		out = {}
		for key, event in saved.items():
			m = re.fullmatch(r"music-practice-(\d{4}-\d{2}-\d{2})", key)
			if m and f"music-{m[1]}-evening" in saved and f"music-{m[1]}-morning" not in saved:
				key += "-evening"
			out[key] = event
		if out != saved:
			frappe.defaults.set_user_default(CALENDAR_KEY, json.dumps(out), row.parent)
