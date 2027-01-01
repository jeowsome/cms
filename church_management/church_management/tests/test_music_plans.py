"""Morning and evening have their own songs, practice and notes: one worship
leader's save must never change, or notify, the other service.

Dates are in 2099 and every test is rolled back. set_worship_plan commits, so
commits are turned off while the tests run.

Run: bench --site <test site> run-tests --module church_management.church_management.tests.test_music_plans
"""
import json
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from church_management.api import music_calendar, music_lineups as lineups, music_schedule as ms, music_team, songs
from church_management.patches.v2027_01 import split_plan_by_service as split

MONTH, YEAR, DAY = "March", 2099, "2099-03-01"  # a Sunday
AM, PM, BOTH = "_test_am_lead@example.com", "_test_pm_lead@example.com", "_test_both@example.com"


class TestMusicPlans(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		commits = patch.object(frappe.db, "commit")
		commits.start()
		self.addCleanup(commits.stop)
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		self.members = {}
		for i, user in enumerate((AM, PM, BOTH)):
			if not frappe.db.exists("User", user):
				frappe.get_doc({
					"doctype": "User", "email": user, "first_name": f"Test{i}", "send_welcome_email": 0,
					"roles": [{"role": "Music Team Member"}, {"role": "Worship Leader"}],
				}).insert(ignore_permissions=True)
			m = frappe.new_doc("Church Member")
			m.update({"envelope_number": f"_T{i}", "firstname": f"Test{i}", "lastname": "Member", "email_address": user})
			m.flags.ignore_mandatory = True
			self.members[user] = m.insert(ignore_permissions=True, ignore_links=True).name
		doc = ms._ensure_schedule(MONTH, YEAR)
		for user, role, svc in (
			(AM, "Worship Lead", "Morning"), (PM, "Worship Lead", "Evening"),
			(BOTH, "Keyboard", "Morning"), (BOTH, "Back Up Singer", "Evening"),
		):
			doc.append("assignments", {
				"sunday_date": DAY, "service_time": svc, "ministry": "Music Team", "music_role": role,
				"member": self.members[user], "member_name": user, "slot_no": 1,
			})
		doc.status = "Published"
		doc.save(ignore_permissions=True)
		self.songs = [
			frappe.get_doc({"doctype": "Song", "title": f"_Test Song {n}", "language": "English"}).insert(ignore_permissions=True).name
			for n in "ABC"
		]

	def save(self, user, *names, **kw):
		frappe.set_user(user)
		return songs.save_setlist(DAY, json.dumps([{"song": n} for n in names]), **kw)

	def plan(self, user, **kw):
		frappe.set_user(user)
		return music_team.set_worship_plan(MONTH, YEAR, DAY, **kw)

	def cards(self, user=BOTH):
		frappe.set_user(user)
		return {s["service"]: s for s in ms._build_services(ms.Ctx(ms.getdate(DAY), ms.getdate(DAY)), [DAY])[0]}

	def titles(self, card):
		return [i["song"] for i in (card["setlist"] or {}).get("items", [])]

	def test_each_service_keeps_its_own_songs(self):
		a, b, c = self.songs
		self.save(AM, a, b, service_time="Morning")
		self.save(PM, c, service_time="Evening")
		cards = self.cards()
		self.assertEqual(self.titles(cards["Morning"]), [a, b])
		self.assertEqual(self.titles(cards["Evening"]), [c])

	def test_each_service_keeps_its_own_practice(self):
		self.plan(AM, practice_datetime="2099-02-28 15:00:00", worship_leader_notes="am", service_time="Morning")
		self.plan(PM, practice_datetime="2099-03-01 16:30:00", worship_leader_notes="pm", service_time="Evening")
		cards = self.cards()
		self.assertEqual(cards["Morning"]["practice_datetime"], "2099-02-28 15:00:00")
		self.assertEqual(cards["Evening"]["practice_datetime"], "2099-03-01 16:30:00")
		self.assertEqual([cards[s]["worship_leader_notes"] for s in ms.SERVICES], ["am", "pm"])

	def test_cannot_change_the_other_service(self):
		for svc, user in (("Evening", AM), ("Morning", PM)):
			with self.assertRaises(frappe.PermissionError):
				self.save(user, self.songs[0], service_time=svc)
			with self.assertRaises(frappe.PermissionError):
				self.plan(user, worship_leader_notes="x", service_time=svc)
			with self.assertRaises(frappe.PermissionError):
				frappe.set_user(user)
				songs.set_setlist_share(DAY, 1, service_time=svc)

	def test_a_page_opened_before_the_change_saves_only_the_service_led(self):
		a, b, _c = self.songs
		self.save(AM, a)
		self.save(PM, b)
		cards = self.cards()
		self.assertEqual((self.titles(cards["Morning"]), self.titles(cards["Evening"])), ([a], [b]))
		# Someone who leads neither or both must say which.
		with patch.object(ms.perms, "is_music_leader", return_value=True), self.assertRaises(frappe.ValidationError):
			self.save(BOTH, a)
		with self.assertRaises(frappe.ValidationError):
			self.save(AM, a, service_time="Noon")

	def test_only_that_lineup_is_notified(self):
		def told():
			return set(frappe.get_all("Music Team Alert", filters={"title": ["like", "%Mar 1%"]}, pluck="user"))

		with patch("church_management.api.music_push.notify"):
			self.save(AM, self.songs[0], service_time="Morning", notify=1)
			self.assertEqual(told(), {BOTH})
			self.plan(AM, practice_datetime="2099-02-28 13:00:00", service_time="Morning")
			self.assertEqual(told(), {BOTH})
			self.plan(PM, practice_datetime="2099-03-01 13:00:00", service_time="Evening")
		self.assertEqual(told(), {BOTH})
		titles = frappe.get_all("Music Team Alert", filters={"user": BOTH, "title": ["like", "%Mar 1%"]}, pluck="title")
		self.assertEqual(sorted(titles), [
			"Practice changed for Sun, Mar 1 (evening)", "Practice changed for Sun, Mar 1 (morning)",
			"Songs for Sun, Mar 1 (morning)",
		])

	def test_new_month_starts_both_practices(self):
		frappe.set_user("Administrator")
		row = ms._ensure_schedule(MONTH, YEAR).sundays[0]
		self.assertTrue(row.practice_datetime)
		self.assertEqual(str(row.practice_datetime), str(row.evening_practice_datetime))

	def test_split_copies_to_both_services_once(self):
		a, b, _c = self.songs
		self.save(AM, a, b, service_time="Morning")
		frappe.set_user("Administrator")
		name = ms._ensure_schedule(MONTH, YEAR).sundays[0].name
		frappe.db.set_value("Sunday Service Info", name, {
			"practice_datetime": "2099-02-28 15:00:00", "evening_practice_datetime": None,
			"worship_leader_notes": "n", "evening_worship_leader_notes": None,
		})
		split.copy_plans()
		split.split_setlists()
		split.split_setlists()
		cards = self.cards()
		self.assertEqual(self.titles(cards["Morning"]), self.titles(cards["Evening"]))
		self.assertEqual(cards["Evening"]["practice_datetime"], "2099-02-28 15:00:00")
		self.assertEqual(cards["Evening"]["worship_leader_notes"], "n")
		self.assertEqual(frappe.db.count("Worship Setlist", {"service_date": DAY}), 2)

	def test_saved_practices_follow_evening_only_members(self):
		ev = {"start": "2099-03-01T10:00:00Z", "role": "", "place": "Church"}
		for user, services in ((PM, ["evening"]), (BOTH, ["morning", "evening"])):
			saved = {"music-practice-2099-03-01": ev, **{f"music-2099-03-01-{s}": ev for s in services}}
			frappe.defaults.set_user_default(music_calendar.KEY, json.dumps(saved), user)
		split.rename_saved_practices()
		frappe.set_user(PM)
		self.assertIn("music-practice-2099-03-01-evening", music_calendar.get_my_calendar())
		frappe.set_user(BOTH)
		self.assertIn("music-practice-2099-03-01", music_calendar.get_my_calendar())

	# ---- every lineup, open spots and volunteering (api/music_lineups.py)

	def skills(self, user, *roles):
		cm = frappe.get_doc("Church Member", self.members[user])
		frappe.set_user("Administrator")
		ms._set_roles(cm, list(roles))
		cm.flags.ignore_mandatory = cm.flags.ignore_links = True
		cm.save(ignore_permissions=True)

	def lineups(self, user):
		frappe.set_user(user)
		with patch.object(lineups, "_published_dates", return_value=[ms.getdate(DAY)]):
			out = lineups.get_lineups()
		return {(s["service"], x["role"], x["slot_no"]): x for s in out["services"] for x in s["slots"]}

	def test_open_spots_follow_skills(self):
		self.skills(AM, "Worship Lead", "Keyboard")
		x = self.lineups(AM)
		self.assertTrue(x[("Evening", "Keyboard", 1)]["can_take"])
		self.assertFalse(x[("Evening", "Bass Guitar", 1)]["can_take"])  # not a skill
		self.assertFalse(x[("Morning", "Bass Guitar", 1)]["can_take"])  # already on that service
		self.assertEqual(x[("Morning", "Keyboard", 1)]["member"], self.members[BOTH])  # sees others' slots
		self.assertNotIn("decline", x[("Evening", "Keyboard", 1)])

	def test_volunteering_takes_the_spot_and_tells_the_leader(self):
		self.skills(AM, "Worship Lead", "Keyboard")
		self.skills(BOTH, "Keyboard", "Back Up Singer")
		frappe.set_user(AM)
		with patch("church_management.api.music_push.notify"):
			lineups.volunteer(DAY, "Evening", "Keyboard")
		got = self.lineups(AM)[("Evening", "Keyboard", 1)]
		self.assertEqual((got["member"], got["status"]), (self.members[AM], "accepted"))
		self.assertIn("volunteered", frappe.get_all("Music Team Alert", filters={"user": PM}, pluck="title", order_by="creation desc")[0])
		with self.assertRaisesRegex(frappe.ValidationError, "already has this spot"):
			lineups.volunteer(DAY, "Evening", "Keyboard")

	def test_volunteering_is_refused(self):
		self.skills(AM, "Worship Lead", "Keyboard")
		frappe.set_user(AM)
		for role, svc in (("Bass Guitar", "Evening"), ("Bass Guitar", "Morning"), ("Laptop", "Evening"), ("No Such Role", "Evening")):
			with self.assertRaises(frappe.ValidationError, msg=f"{role} {svc}"):
				lineups.volunteer(DAY, svc, role)
		name = frappe.db.get_value("Ministry Schedule", {"month": MONTH, "year": YEAR})
		frappe.db.set_value("Ministry Schedule", name, "status", "Draft")
		with self.assertRaisesRegex(frappe.ValidationError, "isn't published"):
			lineups.volunteer(DAY, "Evening", "Keyboard")
		frappe.db.set_value("Ministry Schedule", name, "status", "Published")
		with patch.object(ms.Ctx, "unavailable", return_value=True), self.assertRaisesRegex(frappe.ValidationError, "away"):
			lineups.volunteer(DAY, "Evening", "Keyboard")

	def test_only_worship_leaders_take_worship_lead(self):
		doc = frappe.get_doc("Ministry Schedule", {"month": MONTH, "year": YEAR})
		doc.assignments = [r for r in doc.assignments if r.service_time == "Morning"]
		doc.save(ignore_permissions=True)
		self.skills(BOTH, "Worship Lead", "Keyboard")
		self.assertTrue(self.lineups(BOTH)[("Evening", "Worship Lead", 1)]["can_take"])
		frappe.set_user("Administrator")
		frappe.get_doc("User", BOTH).remove_roles("Worship Leader")
		self.assertFalse(self.lineups(BOTH)[("Evening", "Worship Lead", 1)]["can_take"])

	def test_activities_come_from_the_published_calendar(self):
		frappe.set_user(AM)
		rows = lineups.get_activities()
		self.assertTrue(all(r["end_date"] >= str(ms.getdate()) for r in rows))
		with patch.object(lineups, "published_gpoas", return_value=[]):
			self.assertEqual(lineups.get_activities(), [])

	# ---- reordering songs, and Going / Not going

	def reorder(self, user, *names, svc="Morning"):
		frappe.set_user(user)
		return songs.reorder_setlist(DAY, svc, json.dumps(names))

	def test_reorder_keeps_each_songs_details(self):
		a, b, c = self.songs
		frappe.set_user(AM)
		songs.save_setlist(DAY, json.dumps([
			{"song": a, "section": "Praise", "song_key": "G"}, {"song": b, "notes": "slow"}, {"song": c, "section": "Closing"},
		]), service_time="Morning")
		self.save(PM, a, b, service_time="Evening")
		self.reorder(AM, c, a, b)
		cards = self.cards()
		got = [(i["song"], i["section"], i["song_key"], i["notes"]) for i in cards["Morning"]["setlist"]["items"]]
		self.assertEqual(got, [(c, "Closing", "", ""), (a, "Praise", "G", ""), (b, "", "", "slow")])
		self.assertEqual(self.titles(cards["Evening"]), [a, b])

	def test_reorder_is_refused(self):
		a, b, c = self.songs
		self.save(AM, a, b, service_time="Morning")
		for names in ((a,), (a, b, c), (a, c), (a, a)):  # the list changed meanwhile
			with self.assertRaisesRegex(frappe.ValidationError, "changed by someone else"):
				self.reorder(AM, *names)
		for user in (PM, BOTH):  # leads the other service, or none
			with self.assertRaises(frappe.PermissionError):
				self.reorder(user, b, a)
		with patch.object(ms.perms, "is_music_leader", return_value=True):
			self.reorder(BOTH, b, a)
		self.assertEqual(self.titles(self.cards()["Morning"]), [b, a])

	def activity(self, **kw):
		frappe.set_user("Administrator")
		gpoa = frappe.db.get_value("GPOA", {"year": YEAR}) or frappe.get_doc({"doctype": "GPOA", "year": YEAR}).insert().name
		doc = frappe.new_doc("Church Activity")
		doc.update({
			"title": "_Test Fellowship", "department": lineups.MUSIC_DEPARTMENT, "status": "Confirmed", "gpoa": gpoa,
			"start_date": "2099-03-28", "end_date": "2099-03-28", **kw,
		})
		doc.insert()
		published = patch.object(lineups, "published_gpoas", return_value=[gpoa])
		published.start()
		self.addCleanup(published.stop)
		return doc

	def seen(self, user, doc):
		frappe.set_user(user)
		return next((r for r in lineups.get_activities() if r["name"] == doc.name), None)

	def answer(self, user, doc, reply):
		frappe.set_user(user)
		lineups.reply_activity(doc.name, reply)

	def test_going_and_not_going(self):
		doc = self.activity()
		self.answer(AM, doc, "Going")
		self.answer(PM, doc, "Going")
		self.answer(PM, doc, "Not going")  # changed their mind
		mine = self.seen(AM, doc)
		self.assertEqual((mine["my_reply"], len(mine["going"]), mine["not_going_count"]), ("Going", 1, 1))
		self.assertNotIn("not_going", mine)  # names are for the leaders
		self.assertNotIn("no_answer", mine)
		with patch.object(ms.perms, "is_music_leader", return_value=True):
			self.assertEqual(len(self.seen(AM, doc)["not_going"]), 1)
		self.answer(AM, doc, "")
		self.assertEqual((self.seen(AM, doc)["my_reply"], self.seen(AM, doc)["going"]), ("", []))

	def test_a_moved_activity_asks_again(self):
		doc = self.activity()
		self.answer(AM, doc, "Going")
		frappe.db.set_value("Church Activity", doc.name, {"start_date": "2099-03-21", "end_date": "2099-03-21"})
		mine = self.seen(AM, doc)
		self.assertEqual((mine["my_reply"], mine["moved"], mine["going"]), ("", True, []))
		self.answer(AM, doc, "Going")
		self.assertFalse(self.seen(AM, doc)["moved"])

	def test_replies_are_refused(self):
		doc = self.activity()
		with self.assertRaises(frappe.ValidationError):
			self.answer(AM, doc, "Maybe")
		frappe.db.set_value("Church Activity", doc.name, "status", "Cancelled")
		with self.assertRaisesRegex(frappe.ValidationError, "no longer on the calendar"):
			self.answer(AM, doc, "Going")
		other = self.activity(department="Pasig Men", title="_Test Other")
		with self.assertRaises(frappe.ValidationError):
			self.answer(AM, other, "Going")

	def test_replies_never_block_deleting_an_activity(self):
		doc = self.activity()
		self.answer(AM, doc, "Going")
		frappe.set_user("Administrator")
		frappe.delete_doc("Church Activity", doc.name)
		self.assertFalse(frappe.db.exists("Music Activity Reply", {"activity": doc.name}))

	# ---- reminders

	def reminders(self, user):
		return frappe.get_all("Music Team Alert", filters={"user": user, "alert_type": "activity"},
		                      fields=["title", "detail"], order_by="creation asc")

	def test_reminders_before_an_activity(self):
		for m in self.members.values():  # a role puts them on the team's list
			d = frappe.get_doc("Church Member", m)
			ms._set_roles(d, ["Keyboard"], "Keyboard")
			d.flags.ignore_mandatory = True
			d.save(ignore_permissions=True)
		doc = self.activity(location_details="Church", start_time="09:00:00", end_time="11:00:00")
		self.answer(AM, doc, "Going")
		frappe.set_user("Administrator")
		lineups.remind_activities("2099-03-20")  # 8 days before: too early
		self.assertEqual(self.reminders(PM), [])
		for day in ("2099-03-21", "2099-03-21", "2099-03-24"):  # once, however often it runs
			lineups.remind_activities(day)
		self.assertEqual(self.reminders(AM), [])  # has answered
		week = self.reminders(PM)
		self.assertEqual(len(week), 1)
		self.assertIn("_Test Fellowship on", week[0].title)
		self.assertIn("Church. Are you going?", week[0].detail)
		self.answer(PM, doc, "Not going")
		frappe.set_user("Administrator")
		lineups.remind_activities("2099-03-27")
		lineups.remind_activities("2099-03-27")
		self.assertEqual(len(self.reminders(PM)), 1)  # not going: left alone
		self.assertEqual(len(self.reminders(BOTH)), 2)
		mine = self.reminders(AM)
		self.assertEqual(len(mine), 1)
		self.assertIn("Tomorrow", mine[0].title)
		self.assertIn("You said you're going", mine[0].detail)
		lineups.remind_activities("2099-03-28")  # the day itself: nothing more
		self.assertEqual(len(self.reminders(BOTH)), 2)

	def test_no_reminders_for_tentative_activities(self):
		doc = self.activity(status="Proposed")
		self.assertEqual(lineups.remind_activities("2099-03-27"), {"week": 0, "tomorrow": 0})
		frappe.db.set_value("Church Activity", doc.name, "status", "Confirmed")
		self.assertGreater(lineups.remind_activities("2099-03-27")["tomorrow"], 0)

	# ---- how often songs are sung

	def test_song_plays_count_services_up_to_today(self):
		from church_management.api import song_plays

		a, b, c = self.songs
		today = frappe.utils.getdate()
		for days, svc, names in ((-14, "Morning", (a, b)), (-7, "Morning", (a, a)), (-7, "Evening", (a,)), (7, "Morning", (b,)), (14, "Morning", (b,))):
			frappe.get_doc({
				"doctype": "Worship Setlist", "service_date": frappe.utils.add_days(today, days - 365 * 20), "service_time": svc,
				"items": [{"song": n} for n in names],
			}).insert(ignore_permissions=True)
		frappe.set_user(BOTH)
		with patch.object(song_plays, "getdate", side_effect=lambda d=None: frappe.utils.getdate(d) if d else frappe.utils.add_days(today, -365 * 20)):
			got = song_plays.get_plays()["songs"]
		day = lambda n: str(frappe.utils.add_days(today, n - 365 * 20))
		self.assertEqual((got[a]["times"], got[a]["last"], got[a]["next"]), (3, day(-7), None))  # twice in one service counts once
		self.assertEqual((got[b]["times"], got[b]["last"], got[b]["next"]), (1, day(-14), day(7)))
		self.assertEqual((got[c]["times"], got[c]["last"], got[c]["next"]), (0, None, None))

	# ---- next month's automatic draft

	def test_automatic_draft_keeps_running_every_month(self):
		frappe.db.delete("Singles", {"doctype": "Music Team Settings"})  # nobody has saved the settings yet
		frappe.clear_document_cache("Music Team Settings")
		before = ms.get_settings_dict()
		self.assertTrue(before["auto_draft"] and before["auto_fill_on_decline"])
		real = ms.getdate

		def run(day):
			with patch.object(ms, "getdate", side_effect=lambda d=None: real(d or day)), \
					patch.object(ms, "_auto_assign", return_value=(None, [])) as assign:
				ms.daily_rotation_job()
			return [c.args for c in assign.call_args_list]

		self.assertEqual(run("2098-01-30"), [])  # not release day yet
		self.assertEqual(run("2098-01-31"), [("February", 2098)])
		self.assertEqual(run("2098-01-31"), [])  # once a month
		self.assertEqual(ms.get_settings_dict(), {**before, "last_drafted": "February-2098"})
		self.assertEqual(run("2098-02-28"), [("March", 2098)])

	# ---- extra duties follow the slot

	def give(self, svc, **duties):
		"""Extra duties for the evening/morning lineup: give("Evening", Laptop=BOTH)."""
		frappe.set_user("Administrator")
		doc = ms._ensure_schedule(MONTH, YEAR)
		for duty, user in duties.items():
			doc.append("assignments", {
				"sunday_date": DAY, "service_time": svc, "ministry": "Music Team", "music_role": duty,
				"member": self.members[user], "member_name": user, "slot_no": 1, "confirmed": 1,
			})
		doc.save(ignore_permissions=True)

	def holder(self, duty, svc="Evening"):
		return frappe.db.get_value("Ministry Schedule Assignment", {
			"sunday_date": DAY, "service_time": svc, "music_role": duty}, ["member", "confirmed"])

	def titles_for(self, user):
		return frappe.get_all("Music Team Alert", filters={"user": user}, pluck="title")

	def swap(self, role, giver, taker, svc="Evening"):
		frappe.set_user("Administrator")
		doc = frappe.get_doc({
			"doctype": "Music Swap Request", "schedule": ms._ensure_schedule(MONTH, YEAR).name, "sunday_date": DAY, "service_time": svc,
			"music_role": role, "from_member": self.members[giver], "to_member": self.members[taker], "status": "pending",
			"from_member_name": giver, "to_member_name": taker,
		}).insert(ignore_permissions=True)
		frappe.set_user(taker)
		music_team.respond_swap(doc.name, "accept")

	def test_a_swap_hands_on_the_extra_duty(self):
		self.give("Evening", Laptop=BOTH, Devotion=PM)
		self.swap("Back Up Singer", BOTH, AM)
		self.assertEqual(self.holder("Laptop"), (self.members[AM], 1))  # taking the swap was the yes
		self.assertEqual(self.holder("Back Up Singer"), (self.members[AM], 1))
		self.assertEqual(self.holder("Devotion"), (self.members[PM], 1))  # untouched
		self.assertTrue(any("You also have Laptop" in t for t in self.titles_for(AM)))

	def test_a_duty_nobody_can_take_is_open_and_the_leaders_know(self):
		self.give("Evening", Laptop=BOTH)
		with patch.object(ms, "alert_leaders") as told:
			frappe.set_user("Administrator")
			ms.assign_slot(DAY, "Evening", "Back Up Singer", None)
		self.assertIsNone(self.holder("Laptop"))
		self.assertIn("Open slot: Laptop", told.call_args.args[1])

	def test_a_replacement_takes_only_what_their_role_allows(self):
		self.give("Morning", Devotion=BOTH)
		frappe.set_user("Administrator")
		ms.assign_slot(DAY, "Morning", "Keyboard", self.members[PM])
		self.assertEqual(self.holder("Devotion", "Morning"), (self.members[PM], 0))
		doc = ms._ensure_schedule(MONTH, YEAR)
		row = next(r for r in doc.assignments if r.music_role == "Devotion")
		row.music_role = "Laptop"  # as if a keyboardist had been allowed the laptop
		row.member = self.members[BOTH]
		with patch.object(ms, "alert"):
			ms.pass_on_extras(doc, ms.getdate(DAY), "Morning", heir=self.members[PM])
		self.assertFalse([r for r in doc.assignments if r.music_role == "Laptop"])

	def test_every_service_needs_its_extra_duties(self):
		frappe.set_user("Administrator")
		out = ms.save_rotation_settings(frappe.as_json({"roles": {"Morning": ["Keyboard"], "Evening": ["Keyboard"]}}))
		for svc in ("Morning", "Evening"):
			self.assertEqual(set(out["roles"][svc]), {"Keyboard", "Laptop", "Devotion"})
			self.assertEqual(out["counts"][svc]["Laptop"], 1)

	def test_a_duty_goes_to_someone_else_in_the_lineup(self):
		self.give("Evening", Devotion=BOTH)
		frappe.set_user("Administrator")
		ms.assign_slot(DAY, "Evening", "Back Up Singer", None)
		member, confirmed = self.holder("Devotion")
		self.assertNotEqual(member, self.members[BOTH])
		self.assertEqual(confirmed, 0)

	def test_publishing_asks_first_while_a_duty_is_open(self):
		frappe.set_user("Administrator")
		with patch.object(ms, "_enqueue_lineup_emails"):
			asked = ms.publish_month(MONTH, YEAR)
			self.assertFalse(asked["ok"])
			self.assertTrue(any(x.startswith("Laptop") for x in asked["open_duties"]))
			self.assertTrue(ms.publish_month(MONTH, YEAR, allow_open=1)["ok"])

	def test_a_swap_request_says_which_duties_come_along(self):
		self.give("Evening", Laptop=BOTH)
		frappe.set_user(BOTH)
		with patch.object(frappe, "sendmail"):
			music_team.request_swap(DAY, "Evening", "Back Up Singer", self.members[BOTH], self.members[AM])
		frappe.set_user(AM)
		asked = music_team.list_swap_requests(direction="received", status="pending")
		self.assertEqual([r["comes_with"] for r in asked], [["Laptop"]])
		alert = frappe.get_all("Music Team Alert", filters={"user": AM, "alert_type": "swap"}, pluck="detail")
		self.assertTrue(any("comes with Laptop" in d for d in alert))

	# ---- Sundays another department leads

	def lead_by(self, department="Men", week=None):
		"""The monthly rule, for the week of the month DAY falls in."""
		frappe.set_user("Administrator")
		week = week or (ms.getdate(DAY).day + 6) // 7
		ms.save_rotation_settings(frappe.as_json({"department_sundays": [{"week": week, "department": department}]}))

	def test_a_department_leads_its_sunday_every_month(self):
		self.lead_by(week=2)
		led = ms.led_map(["2098-02-02", "2098-02-09", "2098-03-09", "2098-03-16"])
		self.assertEqual({str(d): n for d, n in led.items()}, {"2098-02-09": "Men", "2098-03-09": "Men"})
		self.assertEqual(ms.led_by("2020-02-09"), "")  # Sundays before the rule stay as they were
		ms.set_led_by("2098-02-09", "Music Team")
		ms.set_led_by("2098-02-16", "Youth")
		self.assertEqual(ms.led_by("2098-02-09"), "")
		self.assertEqual(ms.led_by("2098-02-16"), "Youth")
		ms.set_led_by("2098-02-09", "")
		self.assertEqual(ms.led_by("2098-02-09"), "Men")

	def test_nothing_fills_a_departments_sunday(self):
		self.lead_by()
		before = frappe.db.count("Ministry Schedule Assignment", {"sunday_date": DAY})
		_doc, fills = ms._auto_assign(MONTH, YEAR)
		self.assertTrue(fills)
		self.assertNotIn(DAY, {f["date"] for f in fills})
		self.assertEqual(ms.auto_assign(MONTH, YEAR, DAY, "Evening")["filled"], 0)
		self.assertEqual(frappe.db.count("Ministry Schedule Assignment", {"sunday_date": DAY}), before)
		self.assertFalse([x for x in ms.open_duties(ms._ensure_schedule(MONTH, YEAR)) if ms._fmt_date(DAY) in x])
		for s in ms.get_board(MONTH, YEAR)["services"]:
			self.assertEqual(s["led_by"], "Men" if s["date"] == DAY else "")
			self.assertEqual(any(x["required"] for x in s["slots"]), s["date"] != DAY)

	def test_nobody_volunteers_or_is_picked_on_it(self):
		self.lead_by()
		frappe.db.set_value("Ministry Schedule", {"month": MONTH, "year": YEAR}, "status", "Published")
		frappe.set_user(AM)
		with self.assertRaises(frappe.ValidationError):
			lineups.volunteer(DAY, "Evening", "Beatbox")
		frappe.set_user(BOTH)
		row = frappe.db.get_value("Ministry Schedule Assignment", {
			"sunday_date": DAY, "service_time": "Evening", "member": self.members[BOTH]})
		self.assertIsNone(ms.preview_decline(row)["candidate"])
		self.assertIsNone(ms.decline_slot(row)["filled_by"])

	def test_a_leader_types_in_a_name_without_an_account(self):
		frappe.set_user("Administrator")
		with self.assertRaises(frappe.ValidationError):
			ms.assign_slot(DAY, "Evening", "Beatbox", guest_name="Guest One")  # the music team's Sunday
		self.lead_by()
		ms.assign_slot(DAY, "Evening", "Beatbox", guest_name="  Guest   One ")
		slot = lambda: next(x for s in ms.get_day(DAY)["services"] if s["service"] == "Evening" for x in s["slots"] if x["role"] == "Beatbox")  # noqa: E731
		self.assertEqual((slot()["guest"], slot()["member"]), ("Guest One", None))
		frappe.set_user(BOTH)
		real = ms.getdate
		with patch.object(ms, "getdate", side_effect=lambda d=None: real(d or DAY)):  # My schedule looks 120 days ahead
			cards = ms.get_my_dashboard()["services"]
		mine = next(c for c in cards if c["date"] == DAY and c["service"] == "Evening")
		self.assertEqual(mine["led_by"], "Men")
		self.assertIn("Guest One", [x["guest"] for x in mine["lineup"]])
		self.assertTrue(all(x["member"] or x["guest"] for x in mine["lineup"]))
		frappe.set_user("Administrator")
		ms.assign_slot(DAY, "Evening", "Beatbox", None)
		self.assertIsNone(slot()["guest"])
