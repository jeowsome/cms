"""Music team API — lineup, roles, unavailability, declines, notifications.

All write endpoints emit `music_team_event` over socket.io so other connected
clients refresh their views in real time.
"""
import frappe
from frappe.utils import cint, getdate, now_datetime
import json
import unicodedata
from datetime import timedelta
from difflib import SequenceMatcher

from church_management.api import permissions as perms
from church_management.church_management.doctype.music_team_registration.music_team_registration import clean_envelope


MUSIC_MINISTRY = "Music Team"


def _emit(action, payload=None):
	frappe.publish_realtime(
		"music_team_event",
		{"action": action, "payload": payload or {}},
		after_commit=True,
	)


def _full_name(member):
	from church_management.api.music_schedule import _full_name as display

	return display(member)


@frappe.whitelist(allow_guest=True)
def get_roles():
	"""All Music Team Tag entries — used as the role catalogue."""
	return frappe.get_all(
		"Music Team Tag",
		fields=["name", "tag_label"],
		order_by="creation asc",
	)


@frappe.whitelist()
def get_members():
	"""Music team roster — anyone with at least one music_role_preference row."""
	perms.require_music_access()
	rows = frappe.db.sql(
		"""
		SELECT DISTINCT cm.name, cm.firstname, cm.lastname, cm.nickname, cm.email_address, cm.contact_number
		FROM `tabChurch Member` cm
		JOIN `tabMusic Role Preference` mrp ON mrp.parent = cm.name
		ORDER BY cm.firstname ASC
		""",
		as_dict=True,
	)
	from church_management.api.music_schedule import _member_photos

	photos = _member_photos([m["name"] for m in rows])
	for m in rows:
		m["image"] = photos.get(m["name"])
		prefs = frappe.get_all(
			"Music Role Preference",
			filters={"parent": m["name"]},
			fields=["music_team_tag", "skill_level", "preferred"],
		)
		m["full_name"] = ((m["nickname"] or "").strip()
			or ((m["firstname"] or "") + " " + (m["lastname"] or "")).strip())
		m["roles"] = [p.music_team_tag for p in prefs]
		preferred = next((p for p in prefs if p.preferred), None)
		if not preferred and prefs:
			# fall back to highest skill if nothing is explicitly preferred
			preferred = max(prefs, key=lambda p: int(p.skill_level or 0))
		m["preferred_role"] = preferred.music_team_tag if preferred else None
		m["preferences"] = [dict(p) for p in prefs]
	return rows


@frappe.whitelist()
def set_member_roles(member, roles, preferred=None):
	"""Replace a member's music role preferences. `roles` is a list of tag names
	(or list of {tag, skill_level} dicts). `preferred` is the tag to flag as preferred."""
	# Members can edit their own role preferences; leader can edit anyone's.
	_require_self_or_leader(member)
	if isinstance(roles, str):
		roles = json.loads(roles)
	doc = frappe.get_doc("Church Member", member)
	doc.set("music_role_preference", [])
	for r in roles or []:
		tag = r if isinstance(r, str) else r.get("tag") or r.get("music_team_tag")
		skill = "1" if isinstance(r, str) else str(r.get("skill_level") or "1")
		doc.append(
			"music_role_preference",
			{
				"music_team_tag": tag,
				"skill_level": skill,
				"preferred": 1 if preferred and tag == preferred else 0,
			},
		)
	doc.save(ignore_permissions=False)
	_emit("roles_updated", {"member": member})
	return {"ok": True}


@frappe.whitelist()
def get_lineup(month, year):
	"""Return all music-team assignments for a given Ministry Schedule, grouped by
	{date: {service_time: {role: assignment}}}."""
	perms.require_music_access()
	year = int(year)
	sched = frappe.db.get_value(
		"Ministry Schedule", {"month": month, "year": year}, "name"
	)
	if not sched:
		return {"schedule": None, "sundays": [], "wednesdays": [], "lineup": {}, "open_declines": []}

	doc = frappe.get_doc("Ministry Schedule", sched)
	lineup = {}
	for a in doc.assignments:
		if not a.music_role:
			continue
		key = str(a.sunday_date)
		svc = (a.service_time or "Morning").lower()
		svc = "am" if svc == "morning" else "pm" if svc == "evening" else "am"
		lineup.setdefault(key, {}).setdefault(svc, {})[a.music_role] = {
			"row_name": a.name,
			"member": a.member,
			"member_name": a.member_name,
		}

	sundays = [
		{"sunday_date": str(s.sunday_date), "theme": s.theme, "sermon_title": s.sermon_title}
		for s in (doc.sundays or [])
	]
	wednesdays = [
		{"sunday_date": str(s.sunday_date), "theme": s.theme}
		for s in (doc.wednesdays or [])
	]

	dates = [s["sunday_date"] for s in sundays]
	declines = []
	if dates:
		declines = frappe.get_all(
			"Schedule Decline",
			filters={"sunday_date": ["in", dates], "status": "open"},
			fields=["name", "sunday_date", "service_time", "music_role", "member", "member_name", "reason", "declined_at"],
		)
		for d in declines:
			d["sunday_date"] = str(d["sunday_date"])

	return {
		"schedule": {"name": doc.name, "month": doc.month, "year": doc.year, "status": doc.status},
		"sundays": sundays,
		"wednesdays": wednesdays,
		"lineup": lineup,
		"open_declines": declines,
	}


@frappe.whitelist()
def set_assignment(month, year, sunday_date, service_time, music_role, member, member_name=None):
	"""Create or update one music-team assignment row. Pass empty member to clear."""
	# Whole-lineup edits are for Music Team Leader / Admin (leads use music_schedule.assign_slot).
	perms.require_music_leader()
	year = int(year)
	sched_name = frappe.db.get_value(
		"Ministry Schedule", {"month": month, "year": year}, "name"
	)
	if not sched_name:
		sched = frappe.new_doc("Ministry Schedule")
		sched.month = month
		sched.year = year
		sched.status = "Draft"
		sched.insert()
		sched_name = sched.name

	doc = frappe.get_doc("Ministry Schedule", sched_name)
	svc = "Morning" if (service_time or "").lower() in ("am", "morning") else "Evening"

	target = None
	for row in doc.assignments:
		if (
			str(row.sunday_date) == str(sunday_date)
			and (row.service_time or "") == svc
			and (row.music_role or "") == music_role
		):
			target = row
			break

	if not member:
		if target:
			doc.remove(target)
			doc.save()
			_emit("assignment_cleared", {"schedule": sched_name, "sunday_date": str(sunday_date), "service_time": svc, "music_role": music_role})
		return {"ok": True, "schedule": sched_name}

	name = member_name or _full_name(member)
	if target:
		target.member = member
		target.member_name = name
	else:
		doc.append(
			"assignments",
			{
				"sunday_date": sunday_date,
				"ministry": MUSIC_MINISTRY,
				"service_time": svc,
				"music_role": music_role,
				"member": member,
				"member_name": name,
			},
		)
	doc.save()
	_emit("assignment_set", {
		"schedule": sched_name, "sunday_date": str(sunday_date),
		"service_time": svc, "music_role": music_role, "member": member,
	})
	return {"ok": True, "schedule": sched_name}


@frappe.whitelist()
def publish_schedule(month, year):
	perms.require_music_leader()
	year = int(year)
	sched_name = frappe.db.get_value("Ministry Schedule", {"month": month, "year": year}, "name")
	if not sched_name:
		frappe.throw("Schedule does not exist yet.")
	doc = frappe.get_doc("Ministry Schedule", sched_name)
	doc.status = "Published"
	doc.published_on = now_datetime()
	doc.save()
	_emit("schedule_published", {"schedule": sched_name, "month": month, "year": year})
	return {"ok": True}


@frappe.whitelist()
def list_unavailability(from_date=None, to_date=None):
	perms.require_music_access()
	filters = {}
	if from_date and to_date:
		filters = [["to_date", ">=", from_date], ["from_date", "<=", to_date]]
	rows = frappe.get_all(
		"Member Unavailability",
		filters=filters,
		fields=["name", "member", "member_name", "from_date", "to_date", "kind", "reason"],
		order_by="from_date desc",
	)
	for r in rows:
		r["from_date"] = str(r["from_date"])
		r["to_date"] = str(r["to_date"])
	return rows


@frappe.whitelist()
def create_unavailability(member, from_date, to_date, kind="vacation", reason=""):
	# Member can declare their own dates; leader can declare for anyone.
	_require_self_or_leader(member)
	doc = frappe.new_doc("Member Unavailability")
	doc.member = member
	doc.member_name = _full_name(member)
	doc.from_date = from_date
	doc.to_date = to_date
	doc.kind = kind
	doc.reason = reason
	doc.insert(ignore_permissions=True)  # access is checked above (self or leader)
	_emit("unavailability_added", {"name": doc.name, "member": member})
	return {"ok": True, "name": doc.name}


@frappe.whitelist()
def delete_unavailability(name):
	owner_member = frappe.db.get_value("Member Unavailability", name, "member")
	_require_self_or_leader(owner_member)
	frappe.delete_doc("Member Unavailability", name, ignore_permissions=True)
	_emit("unavailability_removed", {"name": name})
	return {"ok": True}


@frappe.whitelist()
def list_declines(status=None, limit=50):
	perms.require_music_leader()
	filters = {}
	if status:
		filters["status"] = status
	rows = frappe.get_all(
		"Schedule Decline",
		filters=filters,
		fields=["name", "schedule", "sunday_date", "service_time", "music_role", "member", "member_name", "reason", "status", "declined_at"],
		order_by="declined_at desc",
		limit_page_length=int(limit),
	)
	for r in rows:
		r["sunday_date"] = str(r["sunday_date"])
		r["declined_at"] = str(r["declined_at"]) if r.get("declined_at") else None
	return rows


@frappe.whitelist()
def decline_assignment(sunday_date, service_time, music_role, member, reason=""):
	# A member can only decline their own assignment; leader can decline on behalf.
	_require_self_or_leader(member)
	svc = "Morning" if (service_time or "").lower() in ("am", "morning") else "Evening"
	sched_name = None
	row = frappe.db.get_value(
		"Ministry Schedule Assignment",
		{
			"sunday_date": sunday_date,
			"service_time": svc,
			"music_role": music_role,
			"member": member,
		},
		["name", "parent"],
	)
	if row:
		sched_name = row[1]

	doc = frappe.new_doc("Schedule Decline")
	doc.schedule = sched_name
	doc.sunday_date = sunday_date
	doc.service_time = svc
	doc.music_role = music_role
	doc.member = member
	doc.member_name = _full_name(member)
	doc.reason = reason
	doc.status = "open"
	doc.declined_at = now_datetime()
	doc.insert(ignore_permissions=True)
	_emit("decline_created", {
		"name": doc.name, "sunday_date": str(sunday_date),
		"service_time": svc, "music_role": music_role, "member": member,
	})
	return {"ok": True, "name": doc.name}


@frappe.whitelist()
def resolve_decline(name, status="filled"):
	perms.require_music_leader()
	doc = frappe.get_doc("Schedule Decline", name)
	doc.status = status
	doc.save()
	_emit("decline_resolved", {"name": name, "status": status})
	return {"ok": True}


@frappe.whitelist()
def send_notification(notification_type, title, body, sunday_date=None, service_time=None, send_sms=0, recipients=None):
	perms.require_music_leader()
	if isinstance(recipients, str):
		recipients = json.loads(recipients)

	doc = frappe.new_doc("Music Team Notification")
	doc.notification_type = notification_type
	doc.title = title
	doc.body = body
	doc.sunday_date = sunday_date or None
	doc.service_time = service_time or None
	doc.send_sms = 1 if int(send_sms or 0) else 0
	doc.sent_at = now_datetime()

	for r in recipients or []:
		doc.append("recipients", {
			"member": r.get("member"),
			"member_name": r.get("member_name") or _full_name(r.get("member")),
			"music_role": r.get("music_role"),
		})
	doc.insert(ignore_permissions=True)
	# realtime fan-out happens in the doctype's after_insert
	return {"ok": True, "name": doc.name}


@frappe.whitelist()
def list_notifications(limit=20):
	perms.require_music_access()
	rows = frappe.get_all(
		"Music Team Notification",
		fields=["name", "title", "notification_type", "sunday_date", "service_time", "body", "sender", "sent_at"],
		order_by="sent_at desc",
		limit_page_length=int(limit),
	)
	for r in rows:
		r["sunday_date"] = str(r["sunday_date"]) if r.get("sunday_date") else None
		r["sent_at"] = str(r["sent_at"]) if r.get("sent_at") else None
		r["recipient_count"] = frappe.db.count(
			"Music Team Notification Recipient", {"parent": r["name"]}
		)
	return rows


@frappe.whitelist()
def my_assignments(member=None):
	"""All upcoming music-team assignments for a member (used by member-view)."""
	if not member:
		# resolve from session user → linked church member
		email = frappe.session.user
		member = perms.own_member()
	if not member:
		return []
	today = getdate()
	rows = frappe.db.sql(
		"""
		SELECT a.name as row_name, a.sunday_date, a.service_time, a.music_role, a.member,
		       a.member_name, a.confirmed, a.confirmed_on,
		       ms.month, ms.year, ms.status, ms.name as schedule,
		       ssi.theme, ssi.sermon_title,
		       ssi.songs, ssi.practice_datetime, ssi.practice_location, ssi.worship_leader_notes,
		       ssi.evening_songs, ssi.evening_practice_datetime, ssi.evening_practice_location,
		       ssi.evening_worship_leader_notes
		FROM `tabMinistry Schedule Assignment` a
		JOIN `tabMinistry Schedule` ms ON a.parent = ms.name
		LEFT JOIN `tabSunday Service Info` ssi
		       ON ssi.parent = ms.name AND ssi.sunday_date = a.sunday_date
		WHERE a.member = %(m)s
		  AND a.music_role IS NOT NULL AND a.music_role != ''
		  AND a.sunday_date >= %(t)s
		ORDER BY a.sunday_date ASC, a.service_time ASC
		""",
		{"m": member, "t": today},
		as_dict=True,
	)
	from church_management.api import music_schedule as ms
	from church_management.api.songs import setlists_for_dates

	setlists = setlists_for_dates([r["sunday_date"] for r in rows])
	for r in rows:
		r["sunday_date"] = str(r["sunday_date"])
		r["confirmed_on"] = str(r["confirmed_on"]) if r.get("confirmed_on") else None
		plan = ms.plan_of(r, r["service_time"])
		for f in ms.PLAN_FIELDS:
			r.pop(f"evening_{f}", None)
		r.update(plan, songs=plan.pop("songs_text"))
		r["setlist"] = setlists.get((r["sunday_date"], ms._svc(r["service_time"])))
	return rows


# =====================================================================
# Registration + Profile + Auth endpoints
# =====================================================================

import re
import secrets
import string


def _is_leader():
	return perms.is_music_leader()


def _require_leader():
	perms.require_music_leader()


def _own_member():
	"""Return the Church Member linked to the logged-in user, or None."""
	return perms.own_member()


def _require_self_or_leader(member):
	"""Allow if `member` is the session user's own Church Member, otherwise require
	music-leader privileges."""
	if perms.is_music_leader():
		return
	own = _own_member()
	if own and own == member:
		return
	frappe.throw("You can only act on your own assignments.", frappe.PermissionError)


def _gen_temp_password(length=12):
	alphabet = string.ascii_letters + string.digits
	return "".join(secrets.choice(alphabet) for _ in range(length))


@frappe.whitelist(allow_guest=True)
def submit_registration(payload):
	"""Public endpoint — accepts a registration submission and queues a confirmation email."""
	if isinstance(payload, str):
		payload = json.loads(payload)
	required = ["email", "first_name", "last_name", "gender", "birthday", "contact_number"]
	for f in required:
		if not (payload.get(f) or "").strip() if isinstance(payload.get(f), str) else not payload.get(f):
			frappe.throw(f"Missing required field: {f}")
	skills = payload.get("skills") or []
	if not skills:
		frappe.throw("Please select at least one skill.")
	if payload.get("gender") not in ("Male", "Female"):
		frappe.throw("Please choose Male or Female.")
	if perms.LEAD_ROLE in skills and payload["gender"] != "Male":
		frappe.throw("Worship leading is for male members only. Please untick Worship Leader.")

	# Reject duplicate pending registrations for the same email
	existing = frappe.db.get_value(
		"Music Team Registration",
		{"email": payload["email"], "status": "Pending"},
		"name",
	)
	if existing:
		return {"ok": True, "name": existing, "duplicate": True}

	doc = frappe.get_doc({
		"doctype": "Music Team Registration",
		"first_name": payload["first_name"].strip(),
		"last_name": payload["last_name"].strip(),
		"nickname": (payload.get("nickname") or "").strip()[:30],
		"gender": payload["gender"],
		"email": payload["email"].strip().lower(),
		"contact_number": payload["contact_number"].strip(),
		"birthday": payload["birthday"],
		"member_since": (payload.get("member_since") or "").strip(),
		"envelope_number": clean_envelope(payload.get("envelope_number")),
		"status": "Pending",
		"submitted_on": now_datetime(),
	})
	# Soft match by envelope first, fallback to email
	doc.matched_church_member = (
		frappe.db.get_value("Church Member", {"envelope_number": doc.envelope_number}, "name")
		if doc.envelope_number else None
	) or frappe.db.get_value("Church Member", {"email_address": doc.email}, "name")

	for tag in skills:
		doc.append("skills", {"music_team_tag": tag})
	doc.insert(ignore_permissions=True)
	frappe.db.commit()

	try:
		frappe.sendmail(
			recipients=[doc.email],
			subject="Music Team registration received",
			template="music_registration_received",
			args={"first_name": doc.first_name, "registration_id": doc.name},
			now=True,
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Music registration receipt email failed")

	_emit("registration_submitted", {"name": doc.name})
	try:
		from church_management.api import music_push
		from church_management.api.music_schedule import _music_leader_users

		music_push.notify(_music_leader_users(), "New music team sign-up",
		                  f"{doc.first_name} {doc.last_name} signed up. Review it under Sign-ups.",
		                  "/music/registrations", tag="signups")
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Music sign-up push failed")
	return {"ok": True, "name": doc.name}


@frappe.whitelist()
def list_registrations(status=None):
	_require_leader()
	filters = {}
	if status:
		filters["status"] = status
	rows = frappe.get_all(
		"Music Team Registration",
		filters=filters,
		fields=[
			"name", "status", "submitted_on", "first_name", "last_name", "nickname", "gender", "email",
			"contact_number", "birthday", "member_since", "envelope_number",
			"matched_church_member", "linked_music_member", "reviewed_on", "reviewed_by",
			"rejection_reason",
		],
		order_by="submitted_on desc",
		limit_page_length=500,
	)
	members = None  # loaded once, only if a sign-up needs suggestions
	for r in rows:
		r["submitted_on"] = str(r["submitted_on"]) if r.get("submitted_on") else None
		r["reviewed_on"] = str(r["reviewed_on"]) if r.get("reviewed_on") else None
		r["birthday"] = str(r["birthday"]) if r.get("birthday") else None
		skills = frappe.get_all(
			"Church Member Music Tag",
			filters={"parent": r["name"], "parenttype": "Music Team Registration"},
			fields=["music_team_tag"],
		)
		r["skills"] = [s["music_team_tag"] for s in skills]
		# Re-compute soft match preview if absent
		if r["envelope_number"] and not r["matched_church_member"]:
			r["matched_church_member"] = frappe.db.get_value(
				"Church Member", {"envelope_number": r["envelope_number"]}, "name"
			)
		r["suggested_members"] = []
		if r["status"] == "Pending" and not r["matched_church_member"]:
			members = _members_for_matching() if members is None else members
			r["suggested_members"] = _suggest_members(r, members)
		# Placeholders (MT-####) already on the lineup who may be this person;
		# accepting can merge one into the matched record.
		r["placeholder_matches"] = [] if r["status"] != "Pending" else ms_placeholder_matches(
			r["first_name"], r.get("nickname"), exclude=r["matched_church_member"]
		)
		if r["matched_church_member"]:
			cm = frappe.db.get_value(
				"Church Member",
				r["matched_church_member"],
				["firstname", "lastname", "email_address", "envelope_number", "contact_number", "birthday"],
				as_dict=True,
			)
			if cm:
				cm["birthday"] = str(cm["birthday"]) if cm.get("birthday") else None
				r["matched_church_member_data"] = cm
	return rows


def ms_placeholder_matches(first_name, nickname=None, exclude=None):
	from church_management.api.music_schedule import placeholder_matches

	if exclude and (frappe.db.get_value("Church Member", exclude, "envelope_number") or "").startswith("MT-"):
		return []  # already linked to the placeholder itself
	return placeholder_matches(first_name, nickname, exclude)


def _name_words(value):
	"""Lowercase words of a name without accents: "Ma. Peña" -> ["ma", "pena"]."""
	text = unicodedata.normalize("NFKD", value or "")
	return re.findall(r"[a-z]+", "".join(c for c in text if not unicodedata.combining(c)).lower())


def _same_word(a, b):
	"""Equal, or one is the short form of the other ("Ben" for Benjamin)."""
	return a == b or (min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a)))


def name_match(reg, member):
	"""How well a sign-up's name fits a church member: "same" (first and last name
	agree, allowing short forms, nicknames, accents and small typos in the last
	name), "first", "last", or None."""
	mine = _name_words(reg.get("first_name")) + _name_words(reg.get("nickname"))
	theirs = _name_words(member.get("firstname")) + _name_words(member.get("nickname"))
	first = any(_same_word(a, b) for a in mine for b in theirs)
	my_last, their_last = ("".join(_name_words(n)) for n in (reg.get("last_name"), member.get("lastname")))
	last = bool(my_last and their_last) and SequenceMatcher(None, my_last, their_last).ratio() >= 0.85
	if first and (last or not their_last):
		return "same"
	return "first" if first else "last" if last else None


def _suggest_members(reg, members=None):
	"""Church records that may be this registrant, so a sign-up without a (correct)
	envelope number doesn't become a second record: anyone in the church with the
	same name, plus music team members without a login who share a first or last
	name. Unclaimed placeholders (MT-####) are offered by placeholder_matches."""
	out = []
	for r in _members_for_matching() if members is None else members:
		match = name_match(reg, r)
		if not match or (match != "same" and (r.has_login or not r.on_team)):
			continue
		if (r.envelope_number or "").startswith("MT-") and not r.has_login:
			continue
		out.append({
			"name": r.name, "full_name": ((r.firstname or "") + " " + (r.lastname or "")).strip(),
			"envelope_number": r.envelope_number, "same_name": match == "same", "has_login": bool(r.has_login),
		})
	out.sort(key=lambda x: not x["same_name"])
	return out[:6]


def _members_for_matching():
	return frappe.db.sql(
		"""select cm.name, cm.firstname, cm.lastname, cm.nickname, cm.envelope_number,
		  exists (select 1 from `tabMusic Role Preference` p
		    where p.parent = cm.name and p.parenttype = 'Church Member') as on_team,
		  exists (select 1 from `tabUser` u
		    where u.name = cm.email_address and cm.email_address != '') as has_login
		from `tabChurch Member` cm order by cm.firstname, cm.lastname""",
		as_dict=True,
	)


@frappe.whitelist()
def update_registration(name, patch):
	_require_leader()
	if isinstance(patch, str):
		patch = json.loads(patch)
	doc = frappe.get_doc("Music Team Registration", name)
	if doc.status != "Pending":
		frappe.throw("Only pending registrations can be edited.")
	editable = {
		"first_name", "last_name", "nickname", "gender", "email", "contact_number", "birthday",
		"member_since", "envelope_number", "matched_church_member",
	}
	for k, v in (patch or {}).items():
		if k in editable:
			doc.set(k, v)
	if "skills" in (patch or {}):
		doc.set("skills", [])
		for tag in patch["skills"] or []:
			doc.append("skills", {"music_team_tag": tag})
	if doc.gender != "Male":
		doc.set("skills", [s for s in doc.skills or [] if s.music_team_tag != perms.LEAD_ROLE])
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	_emit("registration_updated", {"name": doc.name})
	return {"ok": True}


@frappe.whitelist()
def accept_registration(name, make_worship_leader=0, merge_placeholder=None, create_member=0):
	"""Accept a sign-up: link it to its Church Member, give them a login, and
	(when the leader ticks it) make a male registrant who asked to lead worship
	a Worship Leader straight away. `merge_placeholder` folds a placeholder
	music member (MT-####, e.g. one put on a lineup before they signed up) into
	the matched record, schedule and all.

	Someone with no church record (no envelope yet, e.g. new to the church):
	the chosen placeholder becomes their record, or with create_member=1 a new
	music member is created with the next MT- number."""
	_require_leader()
	doc = frappe.get_doc("Music Team Registration", name)
	if doc.status == "Accepted":
		return {"ok": True, "already": True}

	# Resolve / create Church Member
	church_member = doc.matched_church_member
	if not church_member:
		# Last-chance match by envelope number
		if doc.envelope_number:
			church_member = frappe.db.get_value(
				"Church Member", {"envelope_number": doc.envelope_number}, "name"
			)
	promoted = False
	if not church_member:
		if merge_placeholder:
			if not (frappe.db.get_value("Church Member", merge_placeholder, "envelope_number") or "").startswith("MT-"):
				frappe.throw("Only a music-team placeholder (MT-####) can become their record.")
			church_member, promoted = merge_placeholder, True
		elif frappe.utils.cint(create_member):
			from church_management.api.music_schedule import _next_placeholder_envelope

			new = frappe.new_doc("Church Member")
			new.envelope_number = _next_placeholder_envelope()
			new.firstname = (doc.first_name or "").strip()
			new.lastname = (doc.last_name or "").strip()
			new.insert(ignore_permissions=True)
			church_member = new.name
		else:
			frappe.throw("No church record matches this sign-up. Pick their placeholder from the lineup, or choose \"New music member\" to add them without an envelope number.")

	# Update Church Member contact info if missing
	cm = frappe.get_doc("Church Member", church_member)
	updates = {}
	# The login links to the Church Member by email, so the registration's
	# email wins (a placeholder created by the leader usually has none).
	reg_email = (doc.email or "").strip().lower()
	if reg_email and (cm.email_address or "").strip().lower() != reg_email:
		holder = frappe.db.get_value("Church Member", {"email_address": reg_email, "name": ["!=", cm.name]})
		if holder:
			frappe.throw(f"{reg_email} already belongs to church member {holder}. Match the registration to that record instead.")
		updates["email_address"] = reg_email
	if not cm.contact_number:
		updates["contact_number"] = doc.contact_number
	if doc.gender in ("Male", "Female"):
		updates["gender"] = doc.gender
	if (doc.nickname or "").strip():
		updates["nickname"] = doc.nickname.strip()
	if promoted:
		# The placeholder only had the poster name: take the real details.
		updates.update({"firstname": (doc.first_name or "").strip() or cm.firstname, "lastname": (doc.last_name or "").strip()})
		for k in ("birthday", "member_since"):
			if doc.get(k) and not cm.get(k):
				updates[k] = str(doc.get(k))
		if doc.gender != "Male":
			cm.set("music_role_preference", [p for p in cm.get("music_role_preference") or [] if p.music_team_tag != perms.LEAD_ROLE])
	for k, v in updates.items():
		setattr(cm, k, v)
	# Worship leading is for male members.
	skills = [s for s in doc.skills or [] if not (s.music_team_tag == perms.LEAD_ROLE and doc.gender != "Male")]
	# Sync skills onto Church Member's music_team_tag child
	existing_tags = {t.music_team_tag for t in (cm.get("music_team_tag") or [])}
	for s in skills:
		if s.music_team_tag not in existing_tags:
			cm.append("music_team_tag", {"music_team_tag": s.music_team_tag})
	# Ensure at least one Music Role Preference row so they appear on the roster
	existing_prefs = {p.music_team_tag for p in (cm.get("music_role_preference") or [])}
	for s in skills:
		if s.music_team_tag not in existing_prefs:
			cm.append("music_role_preference", {
				"music_team_tag": s.music_team_tag,
				"skill_level": 3,
				"preferred": 0,
			})
	cm.save(ignore_permissions=True)

	placeholder_lead = False
	if promoted:
		from church_management.api.music_schedule import sync_member_name

		sync_member_name(church_member)  # lineups show the new display name
	elif merge_placeholder:
		from church_management.api.music_schedule import merge_music_member

		if not (frappe.db.get_value("Church Member", merge_placeholder, "envelope_number") or "").startswith("MT-"):
			frappe.throw("Only a music-team placeholder (MT-####) can be merged.")
		placeholder_lead = bool(frappe.db.exists(
			"Music Role Preference", {"parent": merge_placeholder, "music_team_tag": perms.LEAD_ROLE}
		))
		merge_music_member(merge_placeholder, church_member)

	user_name, created = provision_music_user(doc.email, doc.first_name, doc.last_name, send_email=False)
	temp_password = _set_temp_password(user_name) if created else None
	granted_lead = False
	if (
		frappe.utils.cint(make_worship_leader)
		and doc.gender == "Male"
		and (placeholder_lead or any(s.music_team_tag == perms.LEAD_ROLE for s in skills))
	):
		user = frappe.get_doc("User", user_name)
		if "Worship Leader" not in {r.role for r in user.roles or []}:
			user.append("roles", {"role": "Worship Leader"})
			user.flags.ignore_permissions = True
			user.save(ignore_permissions=True)
			frappe.clear_cache(user=user_name)
		granted_lead = True

	# Mark registration accepted + link
	doc.status = "Accepted"
	doc.linked_music_member = church_member
	# The Sign-ups page compares against this one; it's empty when the record was
	# chosen or created on approval.
	doc.matched_church_member = church_member
	doc.reviewed_on = now_datetime()
	doc.reviewed_by = frappe.session.user
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	if temp_password:
		_send_welcome(doc.email, doc.first_name, temp_password)
	if granted_lead:
		from church_management.api.music_schedule import alert

		alert([user_name], "You're now a Worship Leader", "You can lead worship. Reopen the app to see your new tools.", "general", "/music/me")
		_emit("roles_updated", {"member": church_member})

	_emit("registration_accepted", {"name": doc.name})
	return {"ok": True, "user": user_name, "worship_leader": granted_lead}


def provision_music_user(email, first_name, last_name, send_email=True):
	"""Create (or reuse) the website user for a music team member and give them the
	Music Team Member role. Returns (user_name, created). Only a new account gets a
	temporary password (emailed when send_email); an existing account keeps its
	password and just gains the role."""
	email = (email or "").strip().lower()
	created = not frappe.db.exists("User", email)
	if created:
		user = frappe.get_doc({
			"doctype": "User",
			"email": email,
			"first_name": first_name or email.split("@")[0],
			"last_name": last_name or "",
			"send_welcome_email": 0,
			"user_type": "Website User",
			"enabled": 1,
		})
	else:
		user = frappe.get_doc("User", email)
		user.enabled = 1
	if "Music Team Member" not in [r.role for r in user.get("roles") or []]:
		user.append("roles", {"role": "Music Team Member"})
	user.flags.ignore_permissions = True
	if created:
		user.insert(ignore_permissions=True)
	else:
		user.save(ignore_permissions=True)
	if created and send_email:
		temp_password = _set_temp_password(user.name)
		frappe.db.commit()
		_send_welcome(email, first_name, temp_password)
	return user.name, created


def _set_temp_password(user_name):
	from frappe.utils.password import update_password

	temp_password = _gen_temp_password()
	update_password(user_name, temp_password)
	frappe.db.set_value("User", user_name, "reset_password_key", "")
	# Cache flag drives the SPA's "force change password on next login" gate
	frappe.cache().set_value(f"music_temp_pw:{user_name}", "1")
	return temp_password


def _send_welcome(email, first_name, temp_password):
	site_url = frappe.utils.get_url()
	try:
		frappe.sendmail(
			recipients=[email],
			subject="You're in — Music Team account",
			template="music_registration_accepted",
			args={
				"first_name": first_name,
				"email": email,
				"username": frappe.db.get_value("User", email, "username") or "",
				"temp_password": temp_password,
				"login_url": f"{site_url}/church_management#/login",
			},
			now=True,
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Music team welcome email failed")


REG_TO_CM_FIELDS = {
	"email": "email_address",
	"contact_number": "contact_number",
	"birthday": "birthday",
	"first_name": "firstname",
	"last_name": "lastname",
}


@frappe.whitelist()
def apply_match_field(name, field, source):
	"""Sync a single field between the registration and the matched Church Member.
	source = 'submitted' → push registration value to church member.
	source = 'record'    → pull church member value into registration."""
	_require_leader()
	if field not in REG_TO_CM_FIELDS:
		frappe.throw(f"Field '{field}' cannot be synced.")
	doc = frappe.get_doc("Music Team Registration", name)
	if not doc.matched_church_member:
		frappe.throw("No matched Church Member set.")
	cm = frappe.get_doc("Church Member", doc.matched_church_member)
	cm_field = REG_TO_CM_FIELDS[field]
	if source == "submitted":
		setattr(cm, cm_field, getattr(doc, field))
		cm.save(ignore_permissions=True)
	elif source == "record":
		setattr(doc, field, getattr(cm, cm_field))
		doc.save(ignore_permissions=True)
	else:
		frappe.throw("source must be 'submitted' or 'record'.")
	frappe.db.commit()
	_emit("registration_updated", {"name": name})
	return {"ok": True}


@frappe.whitelist()
def reject_registration(name, reason=None):
	_require_leader()
	doc = frappe.get_doc("Music Team Registration", name)
	if doc.status == "Accepted":
		frappe.throw("Already accepted — cannot reject.")
	doc.status = "Rejected"
	doc.rejection_reason = reason or ""
	doc.reviewed_on = now_datetime()
	doc.reviewed_by = frappe.session.user
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	_emit("registration_rejected", {"name": doc.name})
	return {"ok": True}


# ---------------------------------------------------------------------
# Profile (logged-in Music Team Member)
# ---------------------------------------------------------------------


def _resolve_my_member():
	user = frappe.session.user
	if user == "Guest":
		frappe.throw("Login required.", frappe.AuthenticationError)
	# Linked Church Member (by email); administrators have none
	return user, perms.own_member(user)


@frappe.whitelist()
def get_my_music_profile():
	user_name, member = _resolve_my_member()
	user = frappe.get_doc("User", user_name)
	temp_pw_pending = bool(frappe.cache().get_value(f"music_temp_pw:{user_name}"))
	out = {
		"user": user_name,
		"username": user.username or "",
		"first_name": user.first_name,
		"last_name": user.last_name,
		"profile_image": user.user_image,
		"roles": [r.role for r in user.roles],
		"church_member": member,
		"temp_password_pending": temp_pw_pending,
	}
	if member:
		cm = frappe.get_doc("Church Member", member)
		prefs = [
			{"music_team_tag": p.music_team_tag, "skill_level": p.skill_level, "preferred": p.preferred}
			for p in (cm.music_role_preference or [])
		]
		out["envelope_number"] = cm.envelope_number
		out["nickname"] = cm.nickname or ""
		out["gender"] = cm.gender or ""
		out["preferences"] = prefs
		out["skills"] = [t.music_team_tag for t in (cm.music_team_tag or [])]
	return out


@frappe.whitelist()
def update_my_music_profile(patch):
	user_name, member = _resolve_my_member()
	if isinstance(patch, str):
		patch = json.loads(patch)
	user = frappe.get_doc("User", user_name)
	if "first_name" in patch:
		user.first_name = patch["first_name"]
	if "last_name" in patch:
		user.last_name = patch["last_name"]
	if "profile_image" in patch:
		user.user_image = patch["profile_image"]
	if "username" in patch:
		user.username = _clean_username(patch["username"], user_name)
	user.save(ignore_permissions=True)

	if member and "nickname" in patch:
		nickname = (patch["nickname"] or "").strip()
		if len(nickname) > 30:
			frappe.throw("Keep your nickname to 30 characters or fewer.")
		cm = frappe.get_doc("Church Member", member)
		cm.nickname = nickname
		cm.save(ignore_permissions=True)  # a normal save, so the member log records it
		from church_management.api.music_schedule import sync_member_name

		sync_member_name(member)
		_emit("roles_updated", {"member": member})
	frappe.db.commit()
	return {"ok": True}


USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,29}$")


def _clean_username(value, user_name):
	"""A sign-in name: 3-30 lowercase letters, numbers, dot, dash or underscore,
	not taken by anyone else (as a username or an email)."""
	username = (value or "").strip().lower()
	if not USERNAME_RE.match(username):
		frappe.throw("Usernames are 3–30 characters: lowercase letters, numbers, dot, dash or underscore, starting with a letter or number.")
	taken = frappe.db.get_value("User", {"username": username, "name": ["!=", user_name]}) or (
		frappe.db.exists("User", username) and username != user_name
	)
	if taken:
		frappe.throw(f"The username “{username}” is already taken. Try another.")
	return username


@frappe.whitelist()
def change_password(current_password, new_password):
	user_name = frappe.session.user
	if user_name == "Guest":
		frappe.throw("Login required.", frappe.AuthenticationError)
	from frappe.utils.password import check_password, update_password
	try:
		check_password(user_name, current_password)
	except frappe.AuthenticationError:
		frappe.throw("Current password is incorrect.")
	if not new_password or len(new_password) < 8:
		frappe.throw("New password must be at least 8 characters.")
	update_password(user_name, new_password)
	frappe.cache().delete_value(f"music_temp_pw:{user_name}")
	frappe.db.commit()
	return {"ok": True}


@frappe.whitelist(allow_guest=True)
def request_password_reset(email):
	"""Send a password-reset link if the user exists. Always returns ok to avoid user enumeration."""
	if not email:
		return {"ok": True}
	email = email.strip().lower()
	if frappe.db.exists("User", email):
		try:
			user = frappe.get_doc("User", email)
			user.flags.ignore_permissions = True
			user.reset_password(send_email=True)
			frappe.db.commit()
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Music password reset failed")
	return {"ok": True}


@frappe.whitelist(allow_guest=True)
def login(email, password):
	"""Login via the SPA. Returns role hints so the SPA can route correctly."""
	from frappe.auth import LoginManager
	try:
		lm = LoginManager()
		lm.authenticate(user=email, pwd=password)
		lm.post_login()
	except frappe.AuthenticationError:
		frappe.throw("Invalid email or password.", frappe.AuthenticationError)
	roles = frappe.get_roles(frappe.session.user)
	temp_pw_pending = bool(frappe.cache().get_value(f"music_temp_pw:{frappe.session.user}"))
	return {
		"ok": True,
		"user": frappe.session.user,
		"roles": roles,
		"temp_password_pending": temp_pw_pending,
	}


@frappe.whitelist(allow_guest=True)
def logout():
	frappe.local.login_manager.logout()
	frappe.db.commit()
	return {"ok": True}


@frappe.whitelist(allow_guest=True)
def whoami():
	user = frappe.session.user
	roles = frappe.get_roles(user) if user != "Guest" else []
	temp_pw_pending = bool(frappe.cache().get_value(f"music_temp_pw:{user}")) if user != "Guest" else False
	out = {"user": user, "roles": roles, "temp_password_pending": temp_pw_pending}
	out.update(perms.role_flags(user))
	# Linked church member, if any — useful for member-scoped views to avoid
	# a separate round-trip.
	out["church_member"] = perms.own_member(user) if user != "Guest" else None
	out["display_name"], out["user_image"] = None, None
	if user != "Guest":
		u = frappe.db.get_value("User", user, ["full_name", "user_image"], as_dict=True) or {}
		out["user_image"] = u.get("user_image") or None
		out["display_name"] = (
			(_full_name(out["church_member"]) if out["church_member"] else "") or u.get("full_name") or user
		)
	out["impersonated_by"] = frappe.session.data.get("impersonated_by") if user != "Guest" else None
	return out


# =====================================================================
# Member self-actions: confirm + swap requests
# =====================================================================


@frappe.whitelist()
def confirm_assignment(row_name):
	"""Member explicitly confirms availability for an assignment slot."""
	row = frappe.db.get_value(
		"Ministry Schedule Assignment", row_name,
		["name", "parent", "member", "sunday_date", "service_time", "music_role"],
		as_dict=True,
	)
	if not row:
		frappe.throw("Assignment not found.")
	_require_self_or_leader(row.member)
	frappe.db.set_value("Ministry Schedule Assignment", row_name, {
		"confirmed": 1,
		"confirmed_on": now_datetime(),
	})
	# Also resolve any open decline by the same member for the same slot.
	open_dec = frappe.get_all(
		"Schedule Decline",
		filters={
			"sunday_date": row.sunday_date, "service_time": row.service_time,
			"music_role": row.music_role, "member": row.member, "status": "open",
		},
		pluck="name",
	)
	for d in open_dec:
		frappe.db.set_value("Schedule Decline", d, "status", "withdrawn")
	frappe.db.commit()
	_emit("assignment_confirmed", {
		"row_name": row_name, "member": row.member,
		"sunday_date": str(row.sunday_date), "service_time": row.service_time,
		"music_role": row.music_role,
	})
	return {"ok": True}


@frappe.whitelist()
def request_swap(sunday_date, service_time, music_role, from_member, to_member, reason=""):
	"""Member proposes a swap with another team member for one assignment slot.
	Creates a Music Swap Request in `pending` status; the receiving member must
	accept before the assignment is reassigned."""
	_require_self_or_leader(from_member)
	if not to_member or to_member == from_member:
		frappe.throw("Pick a different team member to swap with.")

	svc = "Morning" if (service_time or "").lower() in ("am", "morning") else "Evening"
	# Find the originating assignment row
	row = frappe.db.get_value(
		"Ministry Schedule Assignment",
		{
			"sunday_date": sunday_date, "service_time": svc,
			"music_role": music_role, "member": from_member,
		},
		["name", "parent"], as_dict=True,
	)
	sched = row.parent if row else None

	# Reject duplicate pending requests
	dup = frappe.db.get_value(
		"Music Swap Request",
		{
			"sunday_date": sunday_date, "service_time": svc, "music_role": music_role,
			"from_member": from_member, "to_member": to_member, "status": "pending",
		},
		"name",
	)
	if dup:
		return {"ok": True, "name": dup, "duplicate": True}

	doc = frappe.new_doc("Music Swap Request")
	doc.schedule = sched
	doc.sunday_date = sunday_date
	doc.service_time = svc
	doc.music_role = music_role
	doc.from_member = from_member
	doc.from_member_name = _full_name(from_member)
	doc.to_member = to_member
	doc.to_member_name = _full_name(to_member)
	doc.reason = reason or ""
	doc.status = "pending"
	doc.requested_on = now_datetime()
	doc.insert(ignore_permissions=True)
	frappe.db.commit()

	from church_management.api import music_schedule as ms

	# Extra duties move with the slot, so the person asked should know before saying yes.
	duties = " and ".join(ms.duties_with_slot(from_member, sunday_date, svc, music_role))

	# Notify the receiving member (best-effort email)
	to_email = frappe.db.get_value("Church Member", to_member, "email_address")
	if to_email:
		try:
			frappe.sendmail(
				recipients=[to_email],
				subject=f"Swap request — {svc} service, {sunday_date}",
				message=(
					f"<p>{doc.from_member_name} would like to swap their <b>{music_role}</b> slot "
					f"on {sunday_date} ({svc}) with you.</p>"
					+ (f"<p><b>Comes with:</b> {duties}</p>" if duties else "")
					+ f"<p><b>Reason:</b> {doc.reason or '(none given)'}</p>"
					f"<p>Open the Music Team app to accept or decline.</p>"
				),
				now=True,
			)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Music swap request email failed")

	ms.alert_members([to_member], f"{doc.from_member_name} asks you to take {music_role}",
	                 f"{ms._fmt_date(sunday_date)} {svc}{' · comes with ' + duties if duties else ''}{' · ' + doc.reason if doc.reason else ''}", "swap", "/music/me")
	_emit("swap_requested", {
		"name": doc.name, "sunday_date": str(sunday_date), "service_time": svc,
		"music_role": music_role, "from_member": from_member, "to_member": to_member,
	})
	return {"ok": True, "name": doc.name}


@frappe.whitelist()
def respond_swap(name, response):
	"""Receiving member (or leader) accepts/rejects a swap. On accept, the
	originating Ministry Schedule Assignment row is reassigned to the receiver."""
	if response not in ("accept", "reject"):
		frappe.throw("response must be 'accept' or 'reject'.")
	doc = frappe.get_doc("Music Swap Request", name)
	if doc.status != "pending":
		frappe.throw(f"Swap request is already {doc.status}.")
	# The proposed replacement is the only one (besides leader/admin) who can respond.
	if not perms.is_music_leader():
		own = _own_member()
		if not own or own != doc.to_member:
			frappe.throw("Only the proposed replacement can respond.", frappe.PermissionError)

	doc.responded_on = now_datetime()
	doc.responded_by = frappe.session.user

	from church_management.api import music_schedule as ms

	when = f"{ms._fmt_date(doc.sunday_date)} {doc.service_time}"
	if response == "reject":
		doc.status = "rejected"
		doc.save(ignore_permissions=True)
		ms.alert_members([doc.from_member], f"{doc.to_member_name} can't take {doc.music_role}",
		                 f"{when} — the slot is still yours. Try someone else or decline it.", "swap", "/music/me")
		frappe.db.commit()
		_emit("swap_rejected", {"name": doc.name})
		return {"ok": True}

	# Accept: reassign the slot
	row = frappe.db.get_value(
		"Ministry Schedule Assignment",
		{
			"sunday_date": doc.sunday_date, "service_time": doc.service_time,
			"music_role": doc.music_role, "member": doc.from_member,
		},
		"name",
	)
	if row:
		# Taking the swap is a yes, so the slot is theirs and accepted.
		frappe.db.set_value("Ministry Schedule Assignment", row, {
			"member": doc.to_member,
			"member_name": doc.to_member_name or _full_name(doc.to_member),
			"confirmed": 1,
			"confirmed_on": now_datetime(),
		})
		# An extra duty (Devotion, Laptop) goes to whoever took the slot, if their role allows it.
		from church_management.api import music_schedule as ms

		parent = frappe.db.get_value("Ministry Schedule Assignment", row, "parent")
		sched = frappe.get_doc("Ministry Schedule", parent)
		if ms.pass_on_extras(sched, ms.getdate(doc.sunday_date), doc.service_time, heir=doc.to_member, accepted=True):
			sched.save(ignore_permissions=True)
	doc.status = "applied"
	doc.save(ignore_permissions=True)
	ms.alert_members([doc.from_member], f"{doc.to_member_name} took your {doc.music_role} slot", when, "swap", "/music/me")
	ms.alert_leaders(doc.sunday_date, f"Swap: {doc.music_role} · {when}",
	                 f"{doc.from_member_name} handed it to {doc.to_member_name}{' · ' + doc.reason if doc.reason else ''}.", "swap")
	frappe.db.commit()
	_emit("swap_accepted", {
		"name": doc.name, "row": row,
		"from_member": doc.from_member, "to_member": doc.to_member,
	})
	return {"ok": True, "row": row}


@frappe.whitelist()
def cancel_swap(name):
	"""Originating member (or leader) cancels their pending swap request."""
	doc = frappe.get_doc("Music Swap Request", name)
	if doc.status != "pending":
		frappe.throw(f"Cannot cancel — already {doc.status}.")
	_require_self_or_leader(doc.from_member)
	doc.status = "cancelled"
	doc.responded_on = now_datetime()
	doc.responded_by = frappe.session.user
	doc.save(ignore_permissions=True)
	frappe.db.commit()
	_emit("swap_cancelled", {"name": doc.name})
	return {"ok": True}


@frappe.whitelist()
def list_swap_requests(member=None, status=None, direction=None, limit=50):
	"""Return swap requests visible to the caller.
	  - leader/admin: all
	  - member: their own (sent + received)
	`direction` ∈ {sent, received} optional filter for the member view.
	"""
	perms.require_music_access()
	is_leader = perms.is_music_leader()
	own = _own_member()
	if not is_leader:
		# Force-scope to own member
		if not own:
			return []
		member = own

	filters = []
	if status:
		filters.append(["status", "=", status])
	if member:
		if direction == "sent":
			filters.append(["from_member", "=", member])
		elif direction == "received":
			filters.append(["to_member", "=", member])
		else:
			# both directions
			rows_a = frappe.get_all(
				"Music Swap Request",
				filters=filters + [["from_member", "=", member]],
				fields=["name", "schedule", "sunday_date", "service_time", "music_role",
					"from_member", "from_member_name", "to_member", "to_member_name",
					"reason", "status", "requested_on", "responded_on", "responded_by"],
				order_by="requested_on desc", limit_page_length=int(limit),
			)
			rows_b = frappe.get_all(
				"Music Swap Request",
				filters=filters + [["to_member", "=", member]],
				fields=["name", "schedule", "sunday_date", "service_time", "music_role",
					"from_member", "from_member_name", "to_member", "to_member_name",
					"reason", "status", "requested_on", "responded_on", "responded_by"],
				order_by="requested_on desc", limit_page_length=int(limit),
			)
			seen, merged = set(), []
			for r in rows_a + rows_b:
				if r["name"] in seen:
					continue
				seen.add(r["name"])
				r["sunday_date"] = str(r["sunday_date"]) if r.get("sunday_date") else None
				r["requested_on"] = str(r["requested_on"]) if r.get("requested_on") else None
				r["responded_on"] = str(r["responded_on"]) if r.get("responded_on") else None
				r["direction"] = "sent" if r["from_member"] == member else "received"
				merged.append(r)
			merged.sort(key=lambda x: x["requested_on"] or "", reverse=True)
			return merged

	rows = frappe.get_all(
		"Music Swap Request",
		filters=filters,
		fields=["name", "schedule", "sunday_date", "service_time", "music_role",
			"from_member", "from_member_name", "to_member", "to_member_name",
			"reason", "status", "requested_on", "responded_on", "responded_by"],
		order_by="requested_on desc", limit_page_length=int(limit),
	)
	from church_management.api.music_schedule import _member_photos

	photos = _member_photos({r["from_member"] for r in rows if r.get("from_member")})
	for r in rows:
		r["from_image"] = photos.get(r["from_member"])
		r["sunday_date"] = str(r["sunday_date"]) if r.get("sunday_date") else None
		r["requested_on"] = str(r["requested_on"]) if r.get("requested_on") else None
		r["responded_on"] = str(r["responded_on"]) if r.get("responded_on") else None
	from church_management.api import music_schedule as ms

	for r in rows:
		if r["status"] == "pending":  # what else they'd be taking on
			r["comes_with"] = ms.duties_with_slot(r["from_member"], r["sunday_date"], r["service_time"], r["music_role"])
	return rows


@frappe.whitelist()
def list_swap_candidates(sunday_date, service_time, music_role, exclude_member=None):
	"""Members eligible to take over a slot — same role + not already assigned that
	service + not on declared unavailability."""
	perms.require_music_access()
	svc = "Morning" if (service_time or "").lower() in ("am", "morning") else "Evening"

	# Members with this role
	pool = frappe.db.sql(
		"""
		SELECT DISTINCT cm.name, cm.firstname, cm.lastname, cm.nickname, cm.email_address
		FROM `tabChurch Member` cm
		JOIN `tabMusic Role Preference` mrp ON mrp.parent = cm.name
		WHERE mrp.music_team_tag = %(role)s
		""",
		{"role": music_role},
		as_dict=True,
	)
	# Exclude the requester
	pool = [m for m in pool if m["name"] != exclude_member]
	# Exclude members already assigned to that service+date
	busy_members = set(frappe.get_all(
		"Ministry Schedule Assignment",
		filters={"sunday_date": sunday_date, "service_time": svc},
		pluck="member",
	))
	# Exclude members with declared unavailability covering the date
	unavailable_members = set(frappe.db.sql_list(
		"""
		SELECT DISTINCT member FROM `tabMember Unavailability`
		WHERE %(d)s BETWEEN from_date AND to_date
		""",
		{"d": sunday_date},
	))

	from church_management.api import music_schedule as ms

	# Extra duties (Devotion, Laptop) only pass to someone already in that lineup
	# in a role that allows it.
	if ms.is_extra(music_role):
		d = getdate(sunday_date)
		ctx = ms.Ctx(d, d)
		return [
			{"name": c["member"], "full_name": c["full_name"], "image": c["image"]}
			for c in ctx.extra_candidates(music_role, (d, svc), exclude={exclude_member})
			if c["eligible"]
		]
	# Only Worship Leaders (set by the administrator) can take a Worship Lead slot.
	if music_role == perms.LEAD_ROLE:
		from church_management.api.music_schedule import _roster

		ok = {m["name"] for m in _roster() if m["can_lead_worship"]}
		pool = [m for m in pool if m["name"] in ok]
	out = []
	photos = ms._member_photos([m["name"] for m in pool])
	for m in pool:
		m["image"] = photos.get(m["name"])
		if m["name"] in busy_members or m["name"] in unavailable_members:
			continue
		m["full_name"] = ((m["nickname"] or "").strip()
			or ((m["firstname"] or "") + " " + (m["lastname"] or "")).strip())
		out.append(m)
	return out


# =====================================================================
# Worship Leader: songs + practice plan
# =====================================================================


@frappe.whitelist()
def get_worship_plan(month, year):
	"""The month's worship plans: songs, practice and notes, one entry per service."""
	perms.require_music_access()
	year = int(year)
	sched_name = frappe.db.get_value(
		"Ministry Schedule", {"month": month, "year": year}, "name"
	)
	if not sched_name:
		return {"schedule": None, "sundays": []}
	from church_management.api import music_schedule as ms

	doc = frappe.get_doc("Ministry Schedule", sched_name)
	out = []
	for s in (doc.sundays or []):
		for svc in ms.SERVICES:
			plan = ms.plan_of(s, svc)
			out.append({
				"row_name": s.name,
				"sunday_date": str(s.sunday_date),
				"service_time": svc,
				"theme": s.theme or "",
				"sermon_title": s.sermon_title or "",
				"sermon_passage": s.sermon_passage or "",
				"songs": plan.pop("songs_text"),
				**plan,
			})
	from church_management.api.songs import setlists_for_dates

	setlists = setlists_for_dates([s["sunday_date"] for s in out])
	for s in out:
		s["setlist"] = setlists.get((s["sunday_date"], s["service_time"]))
	return {
		"schedule": {"name": doc.name, "month": doc.month, "year": doc.year, "status": doc.status},
		"sundays": out,
	}


@frappe.whitelist()
def set_worship_plan(month, year, sunday_date, songs=None, practice_datetime=None, practice_location=None, worship_leader_notes=None, notify=1, service_time=None):
	"""A service's worship leader (or a Music Team Leader) sets its songs / practice / notes."""
	from church_management.api import music_schedule as ms

	service_time = ms.service_to_plan(sunday_date, service_time)
	doc = ms._ensure_schedule(month, int(year))
	target = next((s for s in doc.sundays or [] if str(s.sunday_date) == str(sunday_date)), None)
	if not target:
		frappe.throw(f"Sunday {sunday_date} not found in this schedule.")
	before = ms.plan_of(target, service_time)
	given = {
		"songs": songs, "practice_location": practice_location, "worship_leader_notes": worship_leader_notes,
		"practice_datetime": practice_datetime,
	}
	for field, value in given.items():
		if value is not None:
			target.set(ms.plan_field(service_time, field), (value or None) if field == "practice_datetime" else value)
	doc.save(ignore_permissions=True)
	after = ms.plan_of(target, service_time)
	notified = 0
	if after != before and cint(notify):
		def differs(*fields):
			return any(after[f] != before[f] for f in fields)

		label = f"{ms._fmt_date(sunday_date)} ({service_time.lower()})"
		moved = differs("practice_datetime", "practice_location")
		changed = []
		if moved:
			when = frappe.utils.get_datetime(after["practice_datetime"]).strftime("%a, %b %-d %-I:%M %p") if after["practice_datetime"] else "not set"
			changed.append(f"Practice: {when}{' · ' + after['practice_location'] if after['practice_location'] else ''}")
		if differs("worship_leader_notes"):
			changed.append("Notes: " + (after["worship_leader_notes"].strip()[:120] or "cleared"))
		if differs("songs_text"):
			changed.append("Song notes updated")
		title = f"Practice changed for {label}" if moved else f"Plan updated for {label}"
		notified = ms.alert_lineup(sunday_date, title, " · ".join(changed), "practice", merge_minutes=30, svc=service_time)
	frappe.db.commit()
	_emit("worship_plan_updated", {
		"schedule": doc.name, "sunday_date": str(sunday_date), "service_time": service_time,
	})
	return {"ok": True, "notified": notified}
