"""What every musician may see beyond their own slots: all the published
lineups, the open spots they can take themselves, and the music team's own
activities from the church calendar (GPOA).
"""
import frappe
from frappe.utils import add_days, cint, getdate, now_datetime

from church_management.api import music_schedule as ms
from church_management.api import permissions as perms
from church_management.api.gpoa import published_gpoas

MUSIC_DEPARTMENT = "Pasig Music Team"
DAYS_AHEAD = 120


def why_not(ctx, member, occ, role):
	"""Why this member can't take an open `role` at `occ`, or "" when they can."""
	d, svc = occ
	me = next((m for m in ctx.members if m["name"] == member), None)
	if not me:
		return "You're not on the music team list yet."
	if ctx.unavailable(member, d):
		return "You marked yourself away that day."
	mine = ctx.lineup_roles(occ).get(member, [])
	if ms.is_extra(role):
		# Devotion and Laptop go to people already in that lineup.
		if not mine:
			return f"{role} goes to someone already in this lineup."
		if not ms.may_take_extra(role, mine):
			return f"{role} goes to a {' or '.join(sorted(ms.EXTRA_DUTIES[role]))} in this lineup."
		taken = any(r == role and row.get("member") == member for (r, _n), row in ctx.slots.get(occ, {}).items())
		return f"You already have {role} here." if taken else ""
	if mine:
		return f"You're already on this service as {mine[0]}."
	if role not in me["roles"]:
		return f"{role} isn't one of your skills."
	if role == perms.LEAD_ROLE and not me["can_lead_worship"]:
		return "Only worship leaders can take this."
	return ""


def _published_dates():
	"""Upcoming Sundays of published months: drafts stay with the leaders."""
	today = getdate()
	months = frappe.get_all("Ministry Schedule", filters={"status": "Published"}, pluck="name")
	return sorted(set(frappe.get_all(
		"Sunday Service Info",
		filters={
			"parent": ["in", months or ["-"]], "parenttype": "Ministry Schedule", "parentfield": "sundays",
			"sunday_date": ["between", [today, add_days(today, DAYS_AHEAD)]],
		},
		pluck="sunday_date",
	)))


@frappe.whitelist()
def get_lineups():
	"""Every upcoming service of the published months, with the user's own way
	in to each open spot. Who declined, and why, stays with the leaders."""
	perms.require_music_access()
	member = perms.own_member()
	dates = _published_dates()
	if not dates:
		return {"member": member, "services": [], "open_for_me": 0}
	ctx = ms.Ctx(dates[0], dates[-1])
	services, _declines = ms._build_services(ctx, dates)
	open_for_me = 0
	for s in services:
		occ = (getdate(s["date"]), s["service"])
		s["on_it"] = member in ctx.served.get(occ, {})
		slots = []
		for x in s["slots"]:
			if s["led_by"] and not (x["member"] or x["guest"]):
				continue  # the department knows its own team
			slot = {k: x[k] for k in ("role", "slot_no", "label", "member", "member_name", "guest", "image", "status")}
			if not (x["member"] or x["guest"]):
				slot["why_not"] = why_not(ctx, member, occ, x["role"]) if member else "Your login isn't linked to a member yet."
				slot["can_take"] = not slot["why_not"]
				open_for_me += slot["can_take"]
			slot["is_me"] = bool(member and x["member"] == member)
			slots.append(slot)
		s["slots"] = slots
	return {"member": member, "services": services, "open_for_me": open_for_me}


@frappe.whitelist(methods=["POST"])
def volunteer(sunday_date, service_time, music_role, slot_no=1):
	"""Take an open spot yourself. It counts as accepted right away, and the
	worship leader and Music Team Leaders are told."""
	perms.require_music_access()
	member = perms.own_member()
	if not member:
		frappe.throw("Your login isn't linked to a member yet. Ask a music team leader.")
	if service_time not in ms.SERVICES:
		frappe.throw("Choose the morning or the evening service.")
	d, n = getdate(sunday_date), cint(slot_no) or 1
	if d < getdate():
		frappe.throw("This service has already happened.")
	if department := ms.led_by(d):
		frappe.throw(f"{department} leads this Sunday. Ask a music team leader if you'd like to help.")
	name = frappe.db.get_value("Ministry Schedule", {"month": ms.MONTHS[d.month - 1], "year": d.year, "status": "Published"})
	if not name:
		frappe.throw("This lineup isn't published yet.")
	# Two people may tap the same spot: the second one waits here, then sees it taken.
	doc = frappe.get_doc("Ministry Schedule", name, for_update=True)
	row = ms._find_row(doc, d, service_time, music_role, n)
	if row and row.member:
		frappe.throw(f"{ms._full_name(row.member)} already has this spot.")
	occ = (d, service_time)
	ctx = ms.Ctx(d, d)
	if (music_role, n) not in ms.slot_keys(ctx.settings, service_time, ctx.slots.get(occ, {}).keys()):
		frappe.throw("This service doesn't have that spot.")
	if reason := why_not(ctx, member, occ, music_role):
		frappe.throw(reason)
	who = ms._full_name(member)
	vals = {
		"member": member, "member_name": who, "slot_no": n, "confirmed": 1, "confirmed_on": now_datetime(),
		"auto_filled_from": None, "auto_filled_from_name": None,
	}
	if row:
		row.update(vals)
	else:
		doc.append("assignments", {
			"sunday_date": str(d), "ministry": ms.MUSIC_MINISTRY, "service_time": service_time, "music_role": music_role, **vals,
		})
	doc.save(ignore_permissions=True)
	for dn in frappe.get_all("Schedule Decline", filters={
		"sunday_date": d, "service_time": service_time, "music_role": music_role, "status": "open"}, pluck="name", limit=1):
		frappe.db.set_value("Schedule Decline", dn, "status", "filled")
	label = ms.slot_label(music_role, n, ctx.settings, service_time)
	ms.alert_leaders(d, f"{who} volunteered · {ms._fmt_date(d)}", f"{label} ({service_time.lower()})", "accepted")
	ms._emit("assignment_set", {"sunday_date": str(d), "service_time": service_time, "music_role": music_role, "member": member})
	return {"ok": True, "label": label}


def _activities(name=None):
	"""The music team's own upcoming dates from the church calendar, only of
	years the church has published, soonest first."""
	filters = {
		"department": MUSIC_DEPARTMENT, "status": ["in", ["Proposed", "Confirmed"]],
		"gpoa": ["in", published_gpoas() or [""]], "end_date": [">=", getdate()],
	}
	if name:
		filters["name"] = name
	return frappe.get_all(
		"Church Activity", filters=filters,
		fields=["name", "title", "status", "start_date", "end_date", "all_day", "start_time", "venue", "location_details", "notes"],
		order_by="start_date asc, start_time asc", limit_page_length=0,
	)


@frappe.whitelist()
def get_activities():
	"""Fellowships, retreat, parties: each with who is going. Everyone sees who
	is going; who isn't, and who hasn't answered, is for the leaders."""
	perms.require_music_access()
	rows = _activities()
	if not rows:
		return []
	member, leader = perms.own_member(), perms.is_music_leader()
	roster = ms._roster()
	names = {m["name"]: m["full_name"] for m in roster}
	replies = {}
	for r in frappe.get_all(
		"Music Activity Reply", filters={"activity": ["in", [a.name for a in rows]]},
		fields=["activity", "member", "reply", "for_date"], limit_page_length=0,
	):
		replies.setdefault(r.activity, {})[r.member] = r

	out = []
	for a in rows:
		given = replies.get(a.name, {})
		# An answer for another date doesn't count: the activity has moved since.
		now = {m: r.reply for m, r in given.items() if r.for_date == a.start_date}

		def who(reply):
			return sorted((names.get(m) or ms._full_name(m) for m, r in now.items() if r == reply), key=str.casefold)

		going, not_going = who("Going"), who("Not going")
		row = {
			"name": a.name, "title": a.title, "status": a.status,
			"start_date": str(a.start_date), "end_date": str(a.end_date or a.start_date),
			"all_day": a.all_day, "start_time": ms._hhmmss(a.start_time) if a.start_time else None,
			"place": a.location_details or a.venue or "", "notes": a.notes or "",
			"can_reply": bool(member), "my_reply": now.get(member) or "",
			"moved": bool(member and member in given and member not in now),
			"going": going, "not_going_count": len(not_going),
		}
		if leader:
			row["not_going"] = not_going
			row["no_answer"] = [
				m["full_name"] + ("" if m["has_account"] else " (no login)") for m in roster if m["name"] not in now
			]
		out.append(row)
	return out


@frappe.whitelist(methods=["POST"])
def reply_activity(activity, reply=""):
	"""Mark yourself Going or Not going; an empty reply takes the answer back."""
	perms.require_music_access()
	member = perms.own_member()
	if not member:
		frappe.throw("Your login isn't linked to a member yet. Ask a music team leader.")
	if reply not in ("Going", "Not going", ""):
		frappe.throw("Answer Going or Not going.")
	found = _activities(activity)
	if not found:
		frappe.throw("This activity is over or no longer on the calendar.")
	name = frappe.db.get_value("Music Activity Reply", {"activity": activity, "member": member})
	if not reply:
		if name:
			frappe.delete_doc("Music Activity Reply", name, ignore_permissions=True)
	else:
		doc = frappe.get_doc("Music Activity Reply", name) if name else frappe.new_doc("Music Activity Reply")
		doc.update({"activity": activity, "member": member, "reply": reply, "for_date": found[0].start_date})
		doc.save(ignore_permissions=True)
	ms._emit("activity_reply", {"activity": activity})
	return {"ok": True}


def remind_activities(today=None):
	"""Remind members of the team's confirmed activities, in the app and on
	their phone: in the week before, whoever hasn't answered is asked once if
	they're going; the day before, everyone except those not going is told.

	Run once a day by the server's cron (the site's scheduler is off):
	bench --site <site> execute church_management.api.music_lineups.remind_activities
	Nobody gets the same reminder twice, so running it again is harmless."""
	today = getdate(today)
	sent = {"week": 0, "tomorrow": 0}
	for a in _activities():
		days = (a.start_date - today).days
		if a.status != "Confirmed" or not 1 <= days <= 7:
			continue
		answers = dict(frappe.get_all(
			"Music Activity Reply", filters={"activity": a.name, "for_date": a.start_date},
			fields=["member", "reply"], as_list=True,
		))
		on = ms._fmt_date(a.start_date)
		where = " · ".join(x for x in (
			frappe.utils.format_time(a.start_time, "h:mm a") if a.start_time else "", a.location_details or a.venue or "",
		) if x)
		stage, title = ("tomorrow", f"Tomorrow, {on}: {a.title}") if days == 1 else ("week", f"{a.title} on {on}")
		told = set(frappe.get_all("Music Team Alert", filters={"alert_type": "activity", "title": title[:140]}, pluck="user"))
		asked, going = set(), set()
		for m in ms._roster():
			reply = answers.get(m["name"])
			if not m["has_account"] or reply == "Not going" or (reply and stage == "week"):
				continue
			(going if reply else asked).add(ms._member_user(m["name"]))
		for users, line in ((asked, "Are you going? Tap to answer."), (going, "You said you're going.")):
			users -= told | {None}
			if users:
				ms.alert(users, title, ". ".join(x for x in (where, line) if x), "activity", "/music/me")
				sent[stage] += len(users)
	return sent
