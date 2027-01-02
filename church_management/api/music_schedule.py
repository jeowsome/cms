"""Music team scheduling: rotation settings, auto-assign, decline auto-fill,
rest detection, reliability KPIs, attendance logs and per-user alerts.

Slots are `Ministry Schedule Assignment` rows (ministry "Music Team") keyed by
(sunday_date, service_time, music_role). A service is one (date, Morning|Evening)
pair. Every write emits `music_team_event` so open screens refresh.
"""
import calendar
import hashlib
import json
from datetime import date, timedelta

import frappe
from frappe.utils import add_days, cint, getdate, now_datetime

from church_management.api import permissions as perms
from church_management.church_management import member_log

MUSIC_MINISTRY = "Music Team"
SERVICES = ("Morning", "Evening")
MONTHS = list(calendar.month_name)[1:]
HISTORY_LEN = 12
KPI_WINDOW_DAYS = 365
HIDDEN_ROLES = {"Backup Vocals 1", "Backup Vocals 2"}
DEFAULT_ROLES = ["Worship Lead", "Acoustic Guitar", "Bass Guitar", "Keyboard", "Beatbox", "Back Up Singer"]
DEFAULT_COUNTS = {"Back Up Singer": 2}
# Extra duties held on top of a lineup role, never on their own. The value is
# which lineup roles may take it (None = anyone already in that lineup):
# the laptop goes to a backup singer since everyone else holds an instrument.
EXTRA_DUTIES = {"Devotion": None, "Laptop": {"Back Up Singer"}}


def is_extra(role):
	return role in EXTRA_DUTIES


def may_take_extra(duty, lineup_roles):
	"""Can someone holding `lineup_roles` (their main roles in that service) take `duty`?"""
	allowed = EXTRA_DUTIES[duty]
	return bool(lineup_roles) and (allowed is None or bool(set(lineup_roles) & allowed))
MAX_SLOTS_PER_ROLE = 4
LEADER_ROLES = ("Music Team Leader", "Worship Leader")
MUSIC_ROLES = ("Music Team Member", "Worship Leader", "Music Team Leader")
OUTCOMES = ("present", "late", "no_show", "neglected")


def _emit(action, payload=None):
	frappe.publish_realtime(
		"music_team_event", {"action": action, "payload": payload or {}}, after_commit=True
	)


def _parse(value, default=None):
	if value is None or value == "":
		return default
	if isinstance(value, str):
		try:
			return json.loads(value)
		except ValueError:
			return value
	return value


def _svc(value):
	return "Evening" if (value or "").lower() in ("pm", "evening") else "Morning"


# Each service has its own practice, notes and song notes. Both live on the
# Sunday's row: the morning's in the plain fields, the evening's in evening_*.
PLAN_FIELDS = ("songs", "worship_leader_notes", "practice_datetime", "practice_location")
ALL_PLAN_FIELDS = [*PLAN_FIELDS, *(f"evening_{f}" for f in PLAN_FIELDS)]


def plan_field(svc, field):
	return f"evening_{field}" if _svc(svc) == "Evening" else field


def plan_of(row, svc):
	"""One service's plan from a Sunday Service Info row, as the app gets it."""
	v = {f: (row or {}).get(plan_field(svc, f)) for f in PLAN_FIELDS}
	return {
		"practice_datetime": str(v["practice_datetime"]) if v["practice_datetime"] else None,
		"practice_location": v["practice_location"] or "",
		"worship_leader_notes": v["worship_leader_notes"] or "",
		"songs_text": v["songs"] or "",
	}


def service_to_plan(d, service_time=None):
	"""The service whose songs or practice the user may change. A page opened
	before services had their own plans sends none: use the one they lead."""
	if service_time:
		if service_time not in SERVICES:
			frappe.throw("Choose the morning or the evening service.")
		perms.require_lead_or_leader(d, service_time)
		return service_time
	perms.require_lead_or_leader(d)
	led = [s for s in SERVICES if perms.leads_service(d, s)]
	if len(led) != 1:
		frappe.throw("The morning and evening now have their own songs and practice. Refresh the page, then choose the service.")
	return led[0]


def display_name(firstname=None, lastname=None, nickname=None):
	"""What the music team sees: the member's nickname, else first + last name."""
	return (nickname or "").strip() or ((firstname or "") + " " + (lastname or "")).strip()


def _full_name(member):
	if not member:
		return ""
	r = frappe.db.get_value("Church Member", member, ["firstname", "lastname", "nickname"], as_dict=True)
	if not r:
		return member
	return display_name(r.firstname, r.lastname, r.nickname) or member


def lead_not_allowed(gender):
	"""Worship Lead is for male members; an unknown gender isn't blocked."""
	return (gender or "") == "Female"


def _sundays(year, month_num):
	return [
		d for d in calendar.Calendar().itermonthdates(int(year), month_num)
		if d.month == month_num and d.weekday() == 6
	]


def _hhmmss(value):
	"""'16:00:00' from a Time value (timedelta or string), dropping microseconds."""
	if not value:
		return ""
	if isinstance(value, timedelta):
		secs = int(value.total_seconds())
		return f"{secs // 3600:02d}:{secs % 3600 // 60:02d}:00"
	parts = str(value).split(".")[0].split(":")
	return ":".join(p.zfill(2) for p in (parts + ["00", "00"])[:3])


def _month_num(month):
	return MONTHS.index(month) + 1


def _next_month(today=None):
	today = today or getdate()
	y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
	return MONTHS[m - 1], y


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


def _all_roles():
	return [
		r for r in frappe.get_all("Music Team Tag", pluck="name", order_by="creation asc")
		if r not in HIDDEN_ROLES
	]


def get_settings_dict():
	s = frappe.get_single("Music Team Settings")
	roles = _all_roles()
	defaults = [r for r in DEFAULT_ROLES if r in roles] or roles[:5]
	counts = {}
	for svc, rows in (("Morning", s.morning_roles), ("Evening", s.evening_roles)):
		got = {r.music_role: max(1, cint(r.get("slots")) or 1) for r in rows or [] if r.music_role in roles}
		counts[svc] = got or {r: DEFAULT_COUNTS.get(r, 1) for r in defaults}
		# Every service needs its extra duties; a template can't leave them out.
		for duty in EXTRA_DUTIES:
			if duty in roles:
				counts[svc].setdefault(duty, 1)
	morning, evening = list(counts["Morning"]), list(counts["Evening"])
	times = dict(frappe.get_all("Worship Service", fields=["service_name", "start_time"], as_list=True))
	return {
		"release_timing": s.release_timing or "End of Month",
		"auto_draft": cint(s.auto_draft) if s.auto_draft is not None else 1,
		"sunday_lineup_policy": s.sunday_lineup_policy or "Separate lineups",
		"max_consecutive_before_rest": cint(s.max_consecutive_before_rest) or 4,
		"auto_fill_on_decline": cint(s.auto_fill_on_decline) if s.auto_fill_on_decline is not None else 1,
		"roles": {"Morning": morning, "Evening": evening},
		# How many of each role a service needs (e.g. two Back Up Singers).
		"counts": counts,
		"all_roles": roles,
		"practice_weekday": s.practice_weekday or "Saturday",
		# Read the stored value: an unsaved Single fills an empty Time field with "now".
		"practice_time": _hhmmss(frappe.db.get_single_value("Music Team Settings", "practice_time")) or "16:00:00",
		"practice_location": s.practice_location or "Church",
		"service_times": {
			"Morning": _hhmmss(times.get("Morning Worship")) or "09:00:00",
			"Evening": _hhmmss(times.get("Evening Worship")) or "18:00:00",
		},
		"last_drafted": s.last_drafted or "",
		# Sundays of the month another department leads: [{week, department, from}].
		"department_sundays": _parse(s.get("department_sundays"), []) or [],
	}


def led_map(dates, settings=None):
	"""{date: department} for the Sundays another department leads, such as every
	2nd Sunday. Their lineup is that department's: nothing there is filled by
	itself, offered to volunteers or counted as open. A Sunday's own `led_by` wins
	over the monthly rule."""
	dates = [getdate(d) for d in dates]
	if not dates:
		return {}
	rules = {cint(r["week"]): r for r in (settings or get_settings_dict())["department_sundays"]}
	own = {getdate(r.sunday_date): r.led_by for r in frappe.get_all(
		"Sunday Service Info", fields=["sunday_date", "led_by"],
		filters={"sunday_date": ["in", dates], "parenttype": "Ministry Schedule", "parentfield": "sundays", "led_by": ["is", "set"]},
	)}
	out = {}
	for d in dates:
		rule = rules.get((d.day + 6) // 7)
		# Sundays before the rule was made keep their lineups as they were.
		usual = rule["department"] if rule and str(d) >= str(rule.get("from") or "") else ""
		name = own.get(d) or usual
		if name and name != MUSIC_MINISTRY:
			out[d] = name
	return out


def led_by(d, settings=None):
	return led_map([d], settings).get(getdate(d), "")


@frappe.whitelist(methods=["POST"])
def set_led_by(sunday_date, department=""):
	"""Who leads one Sunday: a department, "Music Team", or "" for the usual rule."""
	perms.require_music_leader()
	d = getdate(sunday_date)
	if d.weekday() != 6:
		frappe.throw("Choose a Sunday.")
	doc = _ensure_schedule(MONTHS[d.month - 1], d.year)
	row = next(r for r in doc.sundays if str(r.sunday_date) == str(d))
	row.led_by = (department or "").strip()[:60]
	doc.save(ignore_permissions=True)
	_emit("plan_updated", {"sunday_date": str(d)})
	return {"ok": True, "led_by": led_by(d)}


@frappe.whitelist()
def get_rotation_settings():
	perms.require_music_access()
	out = get_settings_dict()
	month, year = _next_month()
	out["next_month"] = {"month": month, "year": year, **_month_status(month, year)}
	out["release_date"] = str(_release_date(month, year, out["release_timing"]))
	return out


@frappe.whitelist()
def save_rotation_settings(patch):
	perms.require_music_leader()
	patch = _parse(patch, {}) or {}
	s = frappe.get_single("Music Team Settings")
	for k in ("release_timing", "sunday_lineup_policy", "practice_weekday", "practice_location"):
		if k in patch:
			s.set(k, patch[k])
	for k in ("auto_draft", "auto_fill_on_decline"):
		if k in patch:
			s.set(k, 1 if cint(patch[k]) else 0)
	if "max_consecutive_before_rest" in patch:
		s.max_consecutive_before_rest = max(2, min(12, cint(patch["max_consecutive_before_rest"])))
	if "practice_time" in patch:
		s.practice_time = patch["practice_time"] or None
	if "department_sundays" in patch:
		old = {(cint(r["week"]), r["department"]): r.get("from") for r in get_settings_dict()["department_sundays"]}
		rules = {}
		for r in _parse(patch["department_sundays"], []) or []:
			week, name = cint(r.get("week")), (r.get("department") or "").strip()[:60]
			if 1 <= week <= 5 and name:
				rules[week] = {"week": week, "department": name, "from": old.get((week, name)) or str(getdate())}
		s.department_sundays = json.dumps([rules[w] for w in sorted(rules)])
	roles = patch.get("roles") or {}
	counts = patch.get("counts") or {}
	valid = set(_all_roles())
	for svc, field in (("Morning", "morning_roles"), ("Evening", "evening_roles")):
		if svc in roles:
			s.set(field, [
				{"music_role": r, "slots": max(1, min(MAX_SLOTS_PER_ROLE, cint((counts.get(svc) or {}).get(r) or 1)))}
				for r in roles[svc] if r in valid
			])
	s.save(ignore_permissions=True)
	_emit("settings_updated")
	return get_rotation_settings()


def _release_date(month, year, timing):
	"""Day on which `month`'s rotation should go out."""
	first = date(int(year), _month_num(month), 1)
	if timing == "25th of Month":
		prev = first - timedelta(days=1)
		return prev.replace(day=25)
	if timing == "2 Weeks Prior":
		sundays = _sundays(year, _month_num(month))
		return (sundays[0] if sundays else first) - timedelta(days=14)
	return first - timedelta(days=1)  # End of Month


def _month_status(month, year):
	name = frappe.db.get_value("Ministry Schedule", {"month": month, "year": int(year)}, ["name", "status"], as_dict=True)
	if not name:
		return {"schedule": None, "status": None, "assigned": 0}
	assigned = frappe.db.count(
		"Ministry Schedule Assignment",
		{"parent": name.name, "music_role": ["is", "set"], "member": ["is", "set"]},
	)
	return {"schedule": name.name, "status": name.status, "assigned": assigned}


# ---------------------------------------------------------------------------
# Scheduling context: who served when, logs, declines, availability
# ---------------------------------------------------------------------------


class Ctx:
	"""Everything the engine and KPIs need, loaded once for a date window."""

	def __init__(self, start, end):
		self.start = getdate(start)
		self.end = getdate(end)
		self.kpi_start = add_days(getdate(), -KPI_WINDOW_DAYS)
		load_from = min(self.start - timedelta(weeks=HISTORY_LEN), self.kpi_start)
		self.settings = get_settings_dict()
		self.threshold = self.settings["max_consecutive_before_rest"]

		rows = frappe.db.sql(
			"""
			select a.name, a.parent, a.sunday_date, a.service_time, a.music_role, a.slot_no, a.member,
			       a.member_name, a.confirmed, a.confirmed_on, a.auto_filled_from, a.auto_filled_from_name
			from `tabMinistry Schedule Assignment` a
			where a.parenttype = 'Ministry Schedule'
			  and a.music_role is not null and a.music_role != ''
			  and a.sunday_date between %(a)s and %(b)s
			order by a.idx
			""",
			{"a": load_from, "b": self.end},
			as_dict=True,
		)
		# served[(date, svc)] = {member: role}
		self.slots = {}  # {(date, svc): {(role, n): row}}
		self.served = {}
		by_occ = {}
		for r in rows:
			r.sunday_date = getdate(r.sunday_date)
			r.service_time = _svc(r.service_time)
			key = (r.sunday_date, r.service_time)
			by_occ.setdefault(key, []).append(r)
			if r.member:
				self.served.setdefault(key, {})[r.member] = r.music_role
		for key, rs in by_occ.items():
			self.slots[key] = _number_rows(rs)
			for (_role, n), r in self.slots[key].items():
				r.slot_no = n
		self.rows = rows

		self.logs = {}
		for lg in frappe.get_all(
			"Music Attendance Log",
			filters={"sunday_date": [">=", load_from]},
			fields=["name", "member", "sunday_date", "service_time", "outcome", "music_role", "notes"],
		):
			self.logs[(lg.member, getdate(lg.sunday_date), lg.service_time)] = lg

		self.declines = frappe.get_all(
			"Schedule Decline",
			filters={"declined_at": [">=", self.kpi_start]},
			fields=["member", "sunday_date", "service_time", "music_role", "status"],
		)
		self.swaps_in = {}
		for s in frappe.get_all(
			"Music Swap Request",
			filters={"status": "applied", "sunday_date": [">=", self.kpi_start]},
			fields=["to_member"],
		):
			self.swaps_in[s.to_member] = self.swaps_in.get(s.to_member, 0) + 1

		self.unavail = {}
		for u in frappe.get_all(
			"Member Unavailability",
			filters={"to_date": [">=", load_from]},
			fields=["name", "member", "from_date", "to_date", "kind", "reason"],
		):
			u.from_date, u.to_date = getdate(u.from_date), getdate(u.to_date)
			self.unavail.setdefault(u.member, []).append(u)

		self.members = _roster()
		self.names = {m["name"]: m["full_name"] for m in self.members}
		self.photos = {m["name"]: m["image"] for m in self.members}

	def can_lead(self, member):
		return next((m.get("can_lead_worship") for m in self.members if m["name"] == member), False)

	def name_of(self, member, fallback=None):
		if not member:
			return None
		if member not in self.names:
			self.names[member] = _full_name(member)
		return self.names[member] or fallback

	# -- occurrences ---------------------------------------------------------

	@staticmethod
	def occurrences_before(target, count):
		"""The `count` services (date, svc) right before `target`, oldest first."""
		d, svc = target
		out = []
		if svc == "Evening":
			out.append((d, "Morning"))
		cur = d - timedelta(days=(d.weekday() + 1) % 7 or 7)  # previous Sunday
		while len(out) < count:
			out.append((cur, "Evening"))
			if len(out) < count:
				out.append((cur, "Morning"))
			cur -= timedelta(days=7)
		return list(reversed(out[:count]))

	def did_serve(self, member, occ):
		if member not in self.served.get(occ, {}):
			return False
		lg = self.logs.get((member, occ[0], occ[1]))
		return not (lg and lg.outcome in ("no_show", "neglected"))

	def history(self, member, target):
		occs = self.occurrences_before(target, HISTORY_LEN)
		return [{"date": str(o[0]), "service": o[1], "served": 1 if self.did_serve(member, o) else 0} for o in occs]

	def streak(self, hist):
		n = 0
		for h in reversed(hist):
			if not h["served"]:
				break
			n += 1
		return n

	def needs_rest(self, hist):
		recent = sum(h["served"] for h in hist[-6:])
		return self.streak(hist) >= self.threshold or recent >= 5

	def unavailable(self, member, d):
		for u in self.unavail.get(member, []):
			if u.from_date <= d <= u.to_date:
				return u
		return None

	# -- KPIs ----------------------------------------------------------------

	def kpis(self, member):
		today = getdate()
		late = no_show = neglected = present = 0
		for (m, d, _svc), lg in self.logs.items():
			if m != member or d < self.kpi_start:
				continue
			if lg.outcome == "late":
				late += 1
			elif lg.outcome == "no_show":
				no_show += 1
			elif lg.outcome == "neglected":
				neglected += 1
			else:
				present += 1
		rejects = sum(1 for x in self.declines if x.member == member)
		filled = sum(
			1 for r in self.rows
			if r.member == member and r.auto_filled_from and r.sunday_date >= self.kpi_start
		) + self.swaps_in.get(member, 0)
		served_total = sum(
			1 for r in self.rows
			if r.member == member and r.sunday_date < today and self.did_serve(member, (r.sunday_date, r.service_time))
		)
		logged = present + late + no_show + neglected
		score = 100 - 4 * rejects - 5 * late - 15 * (no_show + neglected) + 2 * min(filled, 5)
		return {
			"reliability": max(0, min(100, score)),
			"attendance_rate": round(100 * (present + late) / logged) if logged else None,
			"rejects": rejects,
			"late": late,
			"no_show": no_show,
			"neglected": neglected,
			"present": present,
			"filled_in": filled,
			"served_total": served_total,
		}

	def stats(self, member, target):
		hist = self.history(member, target)
		out = self.kpis(member)
		out.update({
			"history": hist,
			"streak": self.streak(hist),
			"recent_load": sum(h["served"] for h in hist[-6:]),
			"needs_rest": self.needs_rest(hist),
		})
		return out

	# -- ranking -------------------------------------------------------------

	def lineup_roles(self, occ):
		"""{member: [main roles]} for one service (extra duties left out)."""
		out = {}
		for (role, _n), row in self.slots.get(occ, {}).items():
			if row.get("member") and not is_extra(role):
				out.setdefault(row.member, []).append(role)
		return out

	def extra_candidates(self, duty, occ, exclude=()):
		"""People already in this service's lineup who may take an extra duty."""
		lineup = self.lineup_roles(occ)
		taken = {row.member for (role, _n), row in self.slots.get(occ, {}).items() if role == duty and row.get("member")}
		by_name = {m["name"]: m for m in self.members}
		out = []
		for member, roles in lineup.items():
			if member in exclude:
				continue
			m = by_name.get(member) or {"name": member, "full_name": self.name_of(member), "roles": [], "preferred_role": None}
			ok = may_take_extra(duty, roles)
			out.append({
				"member": member,
				"full_name": m["full_name"],
				"image": m.get("image"),
				"preferred": m.get("preferred_role") == duty,
				"plays": duty in (m.get("roles") or []),
				"lineup_roles": roles,
				"busy": member in taken,
				"unavailable": None,
				"streak": 0,
				"needs_rest": False,
				"reliability": self.kpis(member)["reliability"],
				"month_load": 0,
				"not_worship_leader": False,
				"not_allowed": not ok,
				"eligible": ok and member not in taken,
			})
		out.sort(key=lambda c: (not c["eligible"], not c["plays"], not c["preferred"], c["full_name"]))
		return out

	def candidates(self, role, occ, exclude=(), month_load=None):
		"""Members who can take `role` at `occ`, best first."""
		if is_extra(role):
			return self.extra_candidates(role, occ, exclude)
		d, svc = occ
		busy = set(self.lineup_roles(occ).keys())
		out = []
		for m in self.members:
			if role not in m["roles"]:
				continue
			if m["name"] in exclude:
				continue
			hist = self.history(m["name"], occ)
			kp = self.kpis(m["name"])
			un = self.unavailable(m["name"], d)
			not_lead = role == perms.LEAD_ROLE and not m.get("can_lead_worship")
			out.append({
				"member": m["name"],
				"full_name": m["full_name"],
				"image": m["image"],
				"preferred": m["preferred_role"] == role,
				"busy": m["name"] in busy,
				"unavailable": {"kind": un.kind, "reason": un.reason, "to_date": str(un.to_date)} if un else None,
				"streak": self.streak(hist),
				"needs_rest": self.needs_rest(hist),
				"reliability": kp["reliability"],
				"month_load": (month_load or {}).get(m["name"], 0),
				"not_worship_leader": not_lead,
				"eligible": not un and m["name"] not in busy and not not_lead,
			})
		out.sort(key=lambda c: (
			not c["eligible"], c["needs_rest"], c["streak"], c["month_load"],
			not c["preferred"], -c["reliability"], c["full_name"],
		))
		return out

	def best(self, role, occ, exclude=(), month_load=None):
		for c in self.candidates(role, occ, exclude, month_load):
			if c["eligible"]:
				return c
		return None

	def assign_local(self, occ, role, member):
		self.served.setdefault(occ, {})[member] = role


def _roster():
	"""Every music team member (anyone with a role preference), with roles and account state."""
	rows = frappe.db.sql(
		"""
		select cm.name, cm.firstname, cm.lastname, cm.nickname, cm.gender, cm.email_address,
		       cm.contact_number, cm.envelope_number, cm.creation
		from `tabChurch Member` cm
		where exists (select 1 from `tabMusic Role Preference` p where p.parent = cm.name and p.parenttype = 'Church Member')
		order by cm.firstname asc, cm.lastname asc
		""",
		as_dict=True,
	)
	prefs = {}
	for p in frappe.get_all(
		"Music Role Preference",
		filters={"parenttype": "Church Member"},
		fields=["parent", "music_team_tag", "skill_level", "preferred", "creation"],
	):
		prefs.setdefault(p.parent, []).append(p)
	admins = perms.admin_users()
	rows = [r for r in rows if not (r.email_address and r.email_address in admins)]
	emails = [r.email_address for r in rows if r.email_address]
	users = dict(frappe.get_all("User", filters={"name": ["in", emails or ["-"]], "enabled": 1},
	                            fields=["name", "user_image"], as_list=True))
	photos = small_photos(users.values())
	held = {}
	for h in frappe.get_all(
		"Has Role",
		filters={"parent": ["in", list(users) or ["-"]], "parenttype": "User", "role": ["in", list(MUSIC_ROLES)]},
		fields=["parent", "role"],
	):
		held.setdefault(h.parent, set()).add(h.role)
	first_served = dict(frappe.db.sql(
		"""select member, min(sunday_date) from `tabMinistry Schedule Assignment`
		where music_role is not null and music_role != '' and member is not null group by member"""
	))
	out = []
	for r in rows:
		ps = prefs.get(r.name, [])
		preferred = next((p.music_team_tag for p in ps if p.preferred), None)
		since = first_served.get(r.name) or min((p.creation for p in ps), default=r.creation)
		out.append({
			"name": r.name,
			"full_name": display_name(r.firstname, r.lastname, r.nickname) or r.name,
			"legal_name": ((r.firstname or "") + " " + (r.lastname or "")).strip() or r.name,
			"firstname": r.firstname or "",
			"lastname": r.lastname or "",
			"nickname": r.nickname or "",
			"gender": r.gender or "",
			"email": r.email_address or "",
			"contact_number": r.contact_number or "",
			"has_account": bool(r.email_address and r.email_address in users),
			"user": r.email_address if r.email_address in users else None,
			"image": photos.get(users.get(r.email_address)),
			"is_music_leader": "Music Team Leader" in held.get(r.email_address, set()),
			"is_worship_leader": "Worship Leader" in held.get(r.email_address, set()),
			# Only people the administrator made Worship Leader (or Music Team
			# Leader) can be put in the Worship Lead slot.
			# Worship leading is for male members.
			"can_lead_worship": bool(held.get(r.email_address, set()) & {"Worship Leader", "Music Team Leader"})
			and not lead_not_allowed(r.gender),
			"is_placeholder": (r.envelope_number or "").startswith("MT-"),
			"roles": [p.music_team_tag for p in ps],
			"preferred_role": preferred,
			"since": str(getdate(since)) if since else None,
		})
	return out


# ---------------------------------------------------------------------------
# Schedule documents
# ---------------------------------------------------------------------------


def _ensure_schedule(month, year):
	"""The month's Ministry Schedule, created with its Sundays (and practice defaults) if missing."""
	year = int(year)
	name = frappe.db.get_value("Ministry Schedule", {"month": month, "year": year})
	doc = frappe.get_doc("Ministry Schedule", name) if name else frappe.new_doc("Ministry Schedule")
	if not name:
		doc.month, doc.year, doc.status = month, year, "Draft"
	have = {str(s.sunday_date) for s in doc.sundays or []}
	s = get_settings_dict()
	for d in _sundays(year, _month_num(month)):
		if str(d) in have:
			continue
		row = {"sunday_date": str(d)}
		offset = {"Saturday": 1, "Friday": 2, "Thursday": 3, "Wednesday": 4, "Sunday": 0}.get(s["practice_weekday"], 1)
		row["practice_datetime"] = f"{d - timedelta(days=offset)} {s['practice_time']}"
		row["practice_location"] = s["practice_location"]
		for f in ("practice_datetime", "practice_location"):
			row[plan_field("Evening", f)] = row[f]
		doc.append("sundays", row)
	doc.sundays.sort(key=lambda r: str(r.sunday_date))
	for i, r in enumerate(doc.sundays, 1):
		r.idx = i
	if name:
		doc.save(ignore_permissions=True)
	else:
		doc.insert(ignore_permissions=True)
	return doc


def slot_keys(settings, svc, present=()):
	"""(role, n) for every slot a service needs, plus any extra slots already filled."""
	keys = [(r, n) for r in settings["roles"][svc] for n in range(1, settings["counts"][svc].get(r, 1) + 1)]
	keys += [k for k in present if k not in keys]
	# Extra duties come last: they go to people already in the lineup.
	return [k for k in keys if not is_extra(k[0])] + [k for k in keys if is_extra(k[0])]


def clean_extra_duties(doc, d, svc, heir=None, anyone=False):
	"""Take extra duties (Devotion, Laptop) off anyone who is no longer in that
	service's lineup in a role that allows it. `heir`, whoever took their slot,
	gets the duty if their role allows it; with `anyone`, else someone in the lineup
	who may, fewest extra duties first. Returns [(member, duty, new member or None)]."""
	rows = [r for r in doc.assignments or [] if str(r.sunday_date) == str(d) and _svc(r.service_time) == svc and r.music_role]
	lineup = {}
	for r in rows:
		if r.member and not is_extra(r.music_role):
			lineup.setdefault(r.member, []).append(r.music_role)
	dropped = []
	for r in rows:
		if is_extra(r.music_role) and r.member and not may_take_extra(r.music_role, lineup.get(r.member, [])):
			extras = lambda m: [o.music_role for o in rows if o is not r and o.member == m and is_extra(o.music_role)]  # noqa: E731
			able = [m for m in lineup if may_take_extra(r.music_role, lineup[m]) and r.music_role not in extras(m)]
			new = heir if heir in able else min(able, key=lambda m: len(extras(m)), default=None) if anyone else None
			dropped.append((r.member, r.music_role, new))
			if new:
				r.update({"member": new, "member_name": _full_name(new), "confirmed": 0, "confirmed_on": None,
				          "auto_filled_from": None, "auto_filled_from_name": None})
			else:
				doc.remove(r)
	return dropped


def slot_label(role, n, settings=None, svc=None):
	many = n > 1 or (settings and settings["counts"].get(svc, {}).get(role, 1) > 1)
	return f"{role} {n}" if many else role


def _number_rows(rows):
	"""{(role, n): row} — rows keep their slot_no; older rows without one take the next free number."""
	out = {}
	for row in rows:
		n = cint(row.get("slot_no")) or 1
		while (row.music_role, n) in out:
			n += 1
		out[(row.music_role, n)] = row
	return out


def _find_row(doc, d, svc, role, n=1):
	rows = [
		r for r in doc.assignments or []
		if str(r.sunday_date) == str(d) and _svc(r.service_time) == svc and r.music_role
	]
	return _number_rows(rows).get((role, cint(n) or 1))


# ---------------------------------------------------------------------------
# Alerts (per-user in-app feed)
# ---------------------------------------------------------------------------


def _member_user(member):
	email = frappe.db.get_value("Church Member", member, "email_address") if member else None
	return email if email and frappe.db.exists("User", email) else None


def _leader_users(exclude_self=True):
	users = set(frappe.get_all(
		"Has Role", filters={"role": ["in", LEADER_ROLES], "parenttype": "User"}, pluck="parent"
	))
	users = {u for u in users if u not in ("Administrator", "Guest")}
	enabled = set(frappe.get_all("User", filters={"name": ["in", list(users) or ["-"]], "enabled": 1}, pluck="name"))
	if exclude_self:
		enabled.discard(frappe.session.user)
	return enabled


def alert(users, title, detail="", alert_type="general", route="", merge_minutes=0):
	"""In-app alert (+ realtime toast) to each user. With merge_minutes, an unread
	alert with the same title from that window is updated instead of repeated,
	so a run of quick edits (e.g. songs saved one by one) sends one alert."""
	pushed = set()
	for u in {u for u in users if u}:
		pushed.add(u)
		if merge_minutes:
			existing = frappe.db.get_value(
				"Music Team Alert",
				{"user": u, "title": title[:140], "is_read": 0,
				 "creation": [">=", frappe.utils.add_to_date(now_datetime(), minutes=-merge_minutes)]},
				"name",
			)
			if existing:
				frappe.db.set_value("Music Team Alert", existing, "detail", detail)
				continue
		doc = frappe.get_doc({
			"doctype": "Music Team Alert", "user": u, "title": title[:140],
			"detail": detail, "alert_type": alert_type, "route": route, "is_read": 0,
		})
		doc.insert(ignore_permissions=True)
		frappe.publish_realtime(
			"music_alert",
			{"name": doc.name, "title": doc.title, "detail": detail, "alert_type": alert_type, "route": route},
			user=u, after_commit=True,
		)
	if pushed:
		from church_management.api import music_push

		# A merged alert (e.g. songs saved twice) replaces its earlier phone notification.
		tag = ("m" + hashlib.md5(title[:140].encode()).hexdigest()[:16]) if merge_minutes else None
		music_push.notify(pushed, title[:140], detail, route, tag=tag)


def alert_members(members, *args, **kwargs):
	alert([_member_user(m) for m in members], *args, **kwargs)


def _music_leader_users():
	"""Enabled Music Team Leaders (administrators aren't on the team)."""
	users = set(frappe.get_all("Has Role", filters={"role": "Music Team Leader", "parenttype": "User"}, pluck="parent"))
	users -= perms.admin_users()
	return set(frappe.get_all("User", filters={"name": ["in", list(users) or ["-"]], "enabled": 1}, pluck="name"))


def _lineup_members(d, svc=None, roles=None):
	filters = {"sunday_date": getdate(d), "music_role": ["is", "set"], "member": ["is", "set"]}
	if svc:
		filters["service_time"] = _svc(svc)
	if roles:
		filters["music_role"] = ["in", list(roles)]
	return set(frappe.get_all("Ministry Schedule Assignment", filters=filters, pluck="member"))


def alert_lineup(d, title, detail, alert_type, merge_minutes=0, svc=None):
	"""Everyone on that service's lineup (both services without `svc`), except whoever made the change."""
	me = perms.own_member()
	users = {_member_user(m) for m in _lineup_members(d, svc) if m != me}
	alert(users - {frappe.session.user}, title, detail, alert_type, "/music/me", merge_minutes)
	return len({u for u in users if u} - {frappe.session.user})


def alert_leaders(d, title, detail, alert_type, route_for_leaders="/music/lineup"):
	"""That Sunday's worship leader(s) and the Music Team Leaders, except the actor."""
	actor = frappe.session.user
	leads = {_member_user(m) for m in _lineup_members(d, roles=[perms.LEAD_ROLE])} - {None, actor}
	leaders = _music_leader_users() - {actor}
	alert(leaders, title, detail, alert_type, route_for_leaders)
	alert(leads - leaders, title, detail, alert_type, "/music/me")


def _label_row(row):
	n = cint(row.get("slot_no")) or 1
	return f"{row.music_role}{f' {n}' if n > 1 else ''}"


@frappe.whitelist()
def confirm_slots(row_names):
	"""Accept one or more of my slots; the Sunday's worship leader(s) and the
	Music Team Leaders get one alert per Sunday."""
	row_names = _parse(row_names, []) or []
	by_day = {}
	for name in row_names:
		row = _row(name)
		_require_self_or_leader(row.member)
		frappe.db.set_value("Ministry Schedule Assignment", name, {"confirmed": 1, "confirmed_on": now_datetime()})
		for dn in frappe.get_all("Schedule Decline", filters={
			"sunday_date": row.sunday_date, "service_time": row.service_time,
			"music_role": row.music_role, "member": row.member, "status": "open"}, pluck="name"):
			frappe.db.set_value("Schedule Decline", dn, "status", "withdrawn")
		by_day.setdefault((str(row.sunday_date), row.member), []).append(row)
	for (d, member), rows in by_day.items():
		who = _full_name(member)
		what = ", ".join(f"{_label_row(r)} ({_svc(r.service_time).lower()})" for r in rows)
		alert_leaders(d, f"{who} accepted · {_fmt_date(d)}", what, "accepted")
	_emit("assignment_confirmed", {"rows": row_names})
	return {"ok": True}


@frappe.whitelist()
def list_my_alerts(limit=30):
	perms.require_music_access()
	rows = frappe.get_all(
		"Music Team Alert",
		filters={"user": frappe.session.user},
		fields=["name", "title", "detail", "alert_type", "route", "is_read", "creation"],
		order_by="creation desc",
		limit_page_length=cint(limit) or 30,
	)
	for r in rows:
		r["creation"] = str(r["creation"])
	unread = frappe.db.count("Music Team Alert", {"user": frappe.session.user, "is_read": 0})
	return {"alerts": rows, "unread": unread}


@frappe.whitelist()
def mark_alerts_read(names=None):
	perms.require_music_access()
	names = _parse(names, None)
	filters = {"user": frappe.session.user, "is_read": 0}
	if names:
		filters["name"] = ["in", names]
	for n in frappe.get_all("Music Team Alert", filters=filters, pluck="name"):
		frappe.db.set_value("Music Team Alert", n, "is_read", 1, update_modified=False)
	return {"ok": True}


# ---------------------------------------------------------------------------
# Tab badges: unread alerts per page, plus new sign-ups for leaders. Visiting
# a page marks its updates seen, which clears its badge.
# ---------------------------------------------------------------------------

BADGE_TABS = (
	"/music/lineup", "/music/me", "/music/team", "/music/rotation", "/music/songs",
	"/music/registrations", "/music/notify", "/music/availability", "/music/profile", "/music/rhythm",
)
SIGNUPS_SEEN_KEY = "music_signups_seen"


def _tab_of(route):
	route = (route or "").split("?")[0].rstrip("/")
	return next((t for t in BADGE_TABS if route == t or route.startswith(t + "/")), None)


@frappe.whitelist()
def get_badges():
	"""{tab route: count} of updates this user hasn't seen, and the bell's unread total."""
	perms.require_music_access()
	user = frappe.session.user
	counts = {}
	unread = frappe.get_all("Music Team Alert", filters={"user": user, "is_read": 0}, fields=["route"])
	for a in unread:
		t = _tab_of(a.route)
		if t:
			counts[t] = counts.get(t, 0) + 1
	if perms.is_music_leader():
		seen = frappe.defaults.get_user_default(SIGNUPS_SEEN_KEY, user) or "1900-01-01 00:00:00"
		n = frappe.db.count("Music Team Registration", {"status": "Pending", "submitted_on": [">", seen]})
		if n:
			counts["/music/registrations"] = counts.get("/music/registrations", 0) + n
	return {"counts": counts, "unread": len(unread)}


@frappe.whitelist()
def mark_seen(route):
	"""The user opened this page: its alerts count as read and its badge clears."""
	perms.require_music_access()
	user = frappe.session.user
	tab = _tab_of(route)
	if tab:
		names = [
			a.name for a in frappe.get_all(
				"Music Team Alert", filters={"user": user, "is_read": 0}, fields=["name", "route"]
			) if _tab_of(a.route) == tab
		]
		if names:
			frappe.db.sql(
				"update `tabMusic Team Alert` set is_read = 1 where name in %(n)s and user = %(u)s",
				{"n": names, "u": user},
			)
		if tab == "/music/registrations" and perms.is_music_leader():
			frappe.defaults.set_user_default(SIGNUPS_SEEN_KEY, str(now_datetime()), user)
		frappe.db.commit()
	return get_badges()


# ---------------------------------------------------------------------------
# Leader board (one month of services)
# ---------------------------------------------------------------------------


def _fmt_date(d):
	return getdate(d).strftime("%a, %b %-d")


def _guest(row):
	"""The typed name on a slot held by someone who isn't on the music team list."""
	return row.member_name if row and not row.member else None


def _build_services(ctx, dates):
	"""Both services of each date with every slot (numbered per role), its own
	plan and setlist, and open declines. Used by the month board and the day sheet."""
	settings = ctx.settings
	dates = [getdate(d) for d in dates]
	info = {}
	if dates:
		for x in frappe.get_all(
			"Sunday Service Info",
			filters={"sunday_date": ["in", dates], "parenttype": "Ministry Schedule", "parentfield": "sundays"},
			fields=["sunday_date", "theme", "sermon_title", "sermon_passage", *ALL_PLAN_FIELDS],
		):
			info[str(x.sunday_date)] = x

	from church_management.api.songs import setlists_for_dates

	setlists = setlists_for_dates([str(d) for d in dates])
	led = led_map(dates, settings)
	open_declines = frappe.get_all(
		"Schedule Decline",
		filters={"sunday_date": ["in", dates or ["1900-01-01"]], "status": "open"},
		fields=["name", "sunday_date", "service_time", "music_role", "member", "member_name", "reason", "declined_at"],
		order_by="declined_at desc",
	)
	for x in open_declines:
		x["sunday_date"] = str(x["sunday_date"])
		x["declined_at"] = str(x["declined_at"]) if x.get("declined_at") else None
		x["image"] = ctx.photos.get(x["member"])

	services = []
	for d in dates:
		si = info.get(str(d)) or {}
		for svc in SERVICES:
			here = ctx.slots.get((d, svc), {})
			used = set()
			slots = []
			for role, n in slot_keys(settings, svc, here.keys()):
				row = here.get((role, n))
				dec = None
				if not (row and row.member):
					dec = next((x for x in open_declines if x["name"] not in used and x["sunday_date"] == str(d)
					            and _svc(x["service_time"]) == svc and x["music_role"] == role), None)
					if dec:
						used.add(dec["name"])
				lg = ctx.logs.get((row.member, d, svc)) if row and row.member else None
				slots.append({
					"role": role,
					"slot_no": n,
					"label": slot_label(role, n, settings, svc),
					"required": n <= settings["counts"][svc].get(role, 0) and d not in led,
					"row_name": row.name if row else None,
					"member": row.member if row else None,
					"member_name": ctx.name_of(row.member, row.member_name) if row else None,
					"guest": _guest(row),
					"image": ctx.photos.get(row.member) if row else None,
					"status": ("accepted" if row.confirmed else "assigned") if row and row.member else "open",
					"auto_filled_from_name": row.auto_filled_from_name if row else None,
					"decline": dec,
					"attendance": lg.outcome if lg else None,
				})
			services.append({
				"key": f"{d}|{svc}",
				"date": str(d),
				"date_label": _fmt_date(d),
				"service": svc,
				"time": settings["service_times"][svc],
				"is_past": d < getdate(),
				"led_by": led.get(d, ""),
				"theme": si.get("theme") or "",
				"sermon_title": si.get("sermon_title") or "",
				**plan_of(si, svc),
				"setlist": setlists.get((str(d), svc)),
				"slots": slots,
			})
	return services, open_declines


@frappe.whitelist()
def get_day(sunday_date):
	"""One Sunday (both services) for its worship leader, a Music Team Leader or Admin."""
	d = getdate(sunday_date)
	perms.require_lead_or_leader(d)
	ctx = Ctx(d, d)
	services, _dec = _build_services(ctx, [d])
	leader = perms.is_music_leader()
	for s in services:
		# A worship leader manages only the service they lead: lineup, attendance, songs and practice.
		s["can_edit"] = leader or perms.leads_service(d, s["service"])
	members = {}
	for m in ctx.members:
		hist = ctx.history(m["name"], (d, "Morning"))
		un = ctx.unavailable(m["name"], d)
		members[m["name"]] = {"needs_rest": ctx.needs_rest(hist), "away": bool(un)}
	return {"date": str(d), "services": services, "members": members, "settings": {"service_times": ctx.settings["service_times"]}}


@frappe.whitelist()
def get_board(month, year):
	"""A month of services with every slot, setlist and member stats (Music Team Leader / Admin)."""
	perms.require_music_leader()
	year = int(year)
	mnum = _month_num(month)
	sundays = _sundays(year, mnum)
	start, end = date(year, mnum, 1), date(year, mnum, calendar.monthrange(year, mnum)[1])
	ctx = Ctx(start, end)
	settings = ctx.settings

	sched = frappe.db.get_value("Ministry Schedule", {"month": month, "year": year}, ["name", "status", "published_on"], as_dict=True)
	services, open_declines = _build_services(ctx, sundays)

	month_load = {}
	for (d, _svc_), members in ctx.served.items():
		if start <= d <= end:
			for m in members:
				month_load[m] = month_load.get(m, 0) + 1

	target = (sundays[0], "Morning") if sundays else (start, "Morning")
	members = []
	for m in ctx.members:
		st = ctx.stats(m["name"], target)
		members.append({
			**m,
			"needs_rest": st["needs_rest"],
			"streak": st["streak"],
			"reliability": st["reliability"],
			"month_load": month_load.get(m["name"], 0),
			"unavailable": [
				{"from_date": str(u.from_date), "to_date": str(u.to_date), "kind": u.kind, "reason": u.reason}
				for u in ctx.unavail.get(m["name"], []) if u.to_date >= start and u.from_date <= end
			],
		})

	return {
		"month": month,
		"year": year,
		"schedule": {
			"name": sched.name, "status": sched.status,
			"published_on": str(sched.published_on) if sched.published_on else None,
		} if sched else None,
		"settings": settings,
		"services": services,
		"members": members,
		"open_declines": open_declines,
	}


def duties_with_slot(member, d, svc, role):
	"""Extra duties that go along when `member` hands their `role` slot to someone."""
	if is_extra(role):
		return []
	held = frappe.get_all("Ministry Schedule Assignment", filters={
		"sunday_date": getdate(d), "service_time": _svc(svc), "member": member, "music_role": ["in", list(EXTRA_DUTIES)]},
		pluck="music_role", order_by="music_role")
	return [duty for duty in held if may_take_extra(duty, [role])]


def pass_on_extras(doc, d, svc, heir=None, accepted=False):
	"""After a lineup change: hand extra duties on (see clean_extra_duties) and, once
	the month is published, tell those concerned. With `accepted`, the heir already
	said yes (a swap), so what they get is accepted too. Returns whether anything
	changed; the caller saves `doc`."""
	changes = clean_extra_duties(doc, d, svc, heir, anyone=bool(get_settings_dict()["auto_fill_on_decline"]) and not led_by(d))
	if accepted:
		got = {duty for _m, duty, new in changes if new == heir}
		for r in doc.assignments:
			if r.member == heir and r.music_role in got and str(r.sunday_date) == str(d) and _svc(r.service_time) == svc:
				r.update({"confirmed": 1, "confirmed_on": now_datetime()})
	if doc.status == "Published":
		for member, duty, new in changes:
			label = f"{duty} · {_fmt_date(d)} {svc}"
			alert_members([member], f"{duty} on {_fmt_date(d)} {svc} was taken off you",
			              f"You're no longer in that lineup, so {f'{_full_name(new)} has it now' if new else 'the duty went back to the leaders'}.",
			              "assignment", "/music/me")
			if new:
				alert_members([new], f"You also have {label}",
				              f"{_full_name(member)} had it and is no longer in that lineup."
				              + (" It came with the swap you accepted." if accepted and new == heir else " Open My Schedule to accept."),
				              "assignment", "/music/me")
			else:
				alert_leaders(d, f"Open slot: {label}", f"{_full_name(member)} had it and left the lineup. Assign someone.", "open_slot")
	return bool(changes)


@frappe.whitelist()
def slot_candidates(sunday_date, service_time, music_role, slot_no=1):
	"""Ranked members for one slot (Assign sheet)."""
	perms.require_lead_or_leader(sunday_date, service_time)
	d = getdate(sunday_date)
	occ = (d, _svc(service_time))
	ctx = Ctx(d, d)
	row = ctx.slots.get(occ, {}).get((music_role, cint(slot_no) or 1))
	current = row.member if row else None
	if current:
		ctx.served.get(occ, {}).pop(current, None)
	month_load = {}
	for (dd, _s), mm in ctx.served.items():
		if dd.month == d.month and dd.year == d.year:
			for m in mm:
				month_load[m] = month_load.get(m, 0) + 1
	return {"current": current, "candidates": ctx.candidates(music_role, occ, month_load=month_load)}


@frappe.whitelist()
def assign_slot(sunday_date, service_time, music_role, member=None, slot_no=1, guest_name=None):
	"""Set or clear one slot. Music Team Leader / Admin on any date; the worship
	leader of that service on its lineup, except the Worship Lead slot itself.
	On a department's Sunday, `guest_name` puts in someone without an account."""
	d = getdate(sunday_date)
	svc = _svc(service_time)
	n = cint(slot_no) or 1
	if not perms.is_music_leader():
		perms.require_lead_or_leader(d, svc)
		if music_role == perms.LEAD_ROLE:
			frappe.throw("Only a Music Team Leader can change who leads worship.", frappe.PermissionError)
	doc = _ensure_schedule(MONTHS[d.month - 1], d.year)
	row = _find_row(doc, d, svc, music_role, n)
	previous = row.member if row else None
	label = f"{music_role}{f' {n}' if n > 1 else ''}"
	guest_name = " ".join((guest_name or "").split())[:100]
	if guest_name and not member:
		if not led_by(d):
			frappe.throw("Names can be typed in only on a Sunday another department leads.")
		vals = {"member": None, "member_name": guest_name, "confirmed": 0, "confirmed_on": None,
		        "auto_filled_from": None, "auto_filled_from_name": None, "slot_no": n}
		if row:
			row.update(vals)
		else:
			doc.append("assignments", {"sunday_date": str(d), "ministry": MUSIC_MINISTRY, "service_time": svc,
			                           "music_role": music_role, **vals})
		if previous:
			pass_on_extras(doc, d, svc)
		doc.save(ignore_permissions=True)
	elif not member:
		if row:
			doc.remove(row)
			pass_on_extras(doc, d, svc)
			doc.save(ignore_permissions=True)
	else:
		if previous == member:
			return {"ok": True}
		if music_role == perms.LEAD_ROLE and not next(
			(m["can_lead_worship"] for m in _roster() if m["name"] == member), False
		):
			frappe.throw(f"{_full_name(member)} isn't a Worship Leader. The administrator sets that in Team & KPIs.")
		same_service = [
			o for o in doc.assignments or []
			if o is not row and str(o.sunday_date) == str(d) and _svc(o.service_time) == svc and o.member == member and o.music_role
		]
		if is_extra(music_role):
			mains = [o.music_role for o in same_service if not is_extra(o.music_role)]
			if not mains:
				frappe.throw(f"{music_role} goes to someone already in the {svc.lower()} lineup. Put {_full_name(member)} on the lineup first.")
			if not may_take_extra(music_role, mains):
				frappe.throw(f"{music_role} goes to a {' or '.join(sorted(EXTRA_DUTIES[music_role]))} in this lineup — {_full_name(member)} is on {', '.join(mains)}.")
			if any(o.music_role == music_role for o in same_service):
				frappe.throw(f"{_full_name(member)} already has {music_role} on this service.")
		else:
			main = next((o for o in same_service if not is_extra(o.music_role)), None)
			if main:
				frappe.throw(f"{_full_name(member)} is already on the {svc.lower()} service as {main.music_role}.")
		vals = {"member": member, "member_name": _full_name(member), "confirmed": 0, "confirmed_on": None,
		        "auto_filled_from": None, "auto_filled_from_name": None, "slot_no": n}
		if row:
			row.update(vals)
		else:
			doc.append("assignments", {"sunday_date": str(d), "ministry": MUSIC_MINISTRY, "service_time": svc,
			                           "music_role": music_role, **vals})
		pass_on_extras(doc, d, svc, heir=member)
		doc.save(ignore_permissions=True)
		# Assigning someone resolves one open decline on that role.
		for dn in frappe.get_all("Schedule Decline", filters={"sunday_date": d, "service_time": svc, "music_role": music_role, "status": "open"}, pluck="name", limit=1):
			frappe.db.set_value("Schedule Decline", dn, "status", "filled")
		if doc.status == "Published":
			alert_members([member], f"You're on {label} · {_fmt_date(d)} {svc}",
			              "Open My Schedule to accept.", "assignment", "/music/me")
	_emit("assignment_set", {"sunday_date": str(d), "service_time": svc, "music_role": music_role, "member": member})
	return {"ok": True}


def _auto_assign(month, year, only=None, overwrite=False):
	"""Fill empty required slots for the month (or one service). Returns the list of fills."""
	doc = _ensure_schedule(month, year)
	mnum = _month_num(month)
	sundays = _sundays(int(year), mnum)
	start, end = sundays[0], sundays[-1]
	ctx = Ctx(start, end)
	same = ctx.settings["sunday_lineup_policy"] == "Same lineup for both services"
	led = led_map(sundays, ctx.settings)
	month_load = {}
	for (d, _svc_), mm in ctx.served.items():
		if start <= d <= end:
			for m in mm:
				month_load[m] = month_load.get(m, 0) + 1

	fills = []
	for d in sundays:
		if d < getdate() or d in led:
			continue
		for svc in SERVICES:
			occ = (d, svc)
			if only and (str(only[0]) != str(d) or only[1] != svc):
				continue
			for role, n in slot_keys(ctx.settings, svc):
				row = _find_row(doc, d, svc, role, n)
				if row and row.member and not overwrite:
					continue
				choice = None
				if same and svc == "Evening" and not is_extra(role):
					am_row = _find_row(doc, d, "Morning", role, n)
					am_member = am_row.member if am_row else None
					if (am_member and am_member not in ctx.served.get(occ, {}) and not ctx.unavailable(am_member, d)
							and (role != perms.LEAD_ROLE or ctx.can_lead(am_member))):
						choice = {"member": am_member, "full_name": _full_name(am_member)}
				if not choice:
					choice = ctx.best(role, occ, month_load=month_load)
				if not choice:
					continue
				vals = {"member": choice["member"], "member_name": choice["full_name"], "confirmed": 0, "slot_no": n,
				        "confirmed_on": None, "auto_filled_from": None, "auto_filled_from_name": None}
				if row:
					row.update(vals)
				else:
					doc.append("assignments", {"sunday_date": str(d), "ministry": MUSIC_MINISTRY,
					                           "service_time": svc, "music_role": role, **vals})
				ctx.assign_local(occ, role, choice["member"])
				ctx.slots.setdefault(occ, {})[(role, n)] = frappe._dict(member=choice["member"], slot_no=n)
				month_load[choice["member"]] = month_load.get(choice["member"], 0) + 1
				fills.append({"date": str(d), "service": svc, "role": slot_label(role, n, ctx.settings, svc),
				              "member": choice["member"], "member_name": choice["full_name"]})
	if fills:
		doc.save(ignore_permissions=True)
	return doc, fills


@frappe.whitelist()
def auto_assign(month, year, sunday_date=None, service_time=None):
	perms.require_music_leader()
	only = (getdate(sunday_date), _svc(service_time)) if sunday_date else None
	doc, fills = _auto_assign(month, int(year), only=only)
	if doc.status == "Published" and fills:
		by_member = {}
		for f in fills:
			by_member.setdefault(f["member"], []).append(f)
		for m, fs in by_member.items():
			alert_members([m], f"New slot{'s' if len(fs) > 1 else ''} for you",
			              ", ".join(f"{f['role']} · {_fmt_date(f['date'])} {f['service']}" for f in fs),
			              "assignment", "/music/me")
	_emit("assignment_set", {"auto": True, "month": month, "year": year})
	return {"ok": True, "filled": len(fills), "fills": fills}


def open_duties(doc):
	"""Extra duties nobody has yet on upcoming Sundays: ["Devotion · Sun, Jan 10 Morning", ...]."""
	settings = get_settings_dict()
	out = []
	sundays = _sundays(int(doc.year), _month_num(doc.month))
	led = led_map(sundays, settings)
	for d in sundays:
		for svc in SERVICES if d >= getdate() and d not in led else ():
			for role, n in slot_keys(settings, svc):
				row = _find_row(doc, d, svc, role, n) if is_extra(role) else None
				if is_extra(role) and not (row and row.member):
					out.append(f"{slot_label(role, n, settings, svc)} · {_fmt_date(d)} {svc}")
	return out


@frappe.whitelist()
def publish_month(month, year, allow_open=0):
	"""Publish a month's lineup and tell everyone on it. While a Laptop or Devotion
	has nobody, it returns those as `open_duties` instead, unless `allow_open`."""
	perms.require_music_leader()
	year = int(year)
	doc = _ensure_schedule(month, year)
	if not any(r.music_role and r.member for r in doc.assignments or []):
		frappe.throw("Nothing to publish yet — assign or auto-fill the lineup first.")
	missing = [] if cint(allow_open) else open_duties(doc)
	if missing:
		return {"ok": False, "open_duties": missing}
	doc.status = "Published"
	doc.published_on = now_datetime()
	doc.save(ignore_permissions=True)
	counts = {}
	for r in doc.assignments or []:
		if r.music_role and r.member:
			counts[r.member] = counts.get(r.member, 0) + 1
	for m, n in counts.items():
		alert_members([m], f"{month} rotation is out", f"You have {n} slot{'s' if n != 1 else ''} this month. Accept them in My Schedule.", "rotation", "/music/me")
	# Emails go out from a background worker and are sent straight away, so they
	# don't wait on the scheduler's email queue.
	_enqueue_lineup_emails(month, year, enqueue_after_commit=True)
	_emit("schedule_published", {"month": month, "year": year})
	return {"ok": True, "notified": len(counts)}


def lineup_emails(month, year):
	"""One email per person with an email address on a month's lineup:
	{email: template args}. Their slots are grouped per service (main role first,
	then extra duties), plus the dates they lead worship."""
	year = int(year)
	name = frappe.db.get_value("Ministry Schedule", {"month": month, "year": year})
	if not name:
		return {}
	rows = frappe.get_all(
		"Ministry Schedule Assignment",
		filters={"parent": name, "parenttype": "Ministry Schedule", "music_role": ["is", "set"], "member": ["is", "set"]},
		fields=["member", "sunday_date", "service_time", "music_role", "slot_no"],
	)
	base = frappe.utils.get_url() + "/church_management#"
	by_member = {}
	for r in rows:
		by_member.setdefault(r.member, []).append(r)
	out = {}
	for member, mine in by_member.items():
		cm = frappe.db.get_value("Church Member", member, ["email_address", "nickname"], as_dict=True) or {}
		email = (cm.get("email_address") or "").strip().lower()
		if not email:
			continue
		groups = {}
		for r in mine:
			groups.setdefault((getdate(r.sunday_date), _svc(r.service_time)), []).append(r.music_role)
		assignments = []
		for (d, svc) in sorted(groups, key=lambda k: (k[0], SERVICES.index(k[1]))):
			roles = sorted(dict.fromkeys(groups[(d, svc)]), key=lambda x: (is_extra(x), x))
			assignments.append({"date": d.strftime("%a, %b %-d"), "service": svc, "roles": " + ".join(roles)})
		leads = sorted({getdate(r.sunday_date) for r in mine if r.music_role == perms.LEAD_ROLE})
		out[email] = {
			"member": member,
			"greeting": (cm.get("nickname") or "").strip() or email,
			"month": month,
			"year": year,
			"assignments": assignments,
			"lead_dates": ", ".join(d.strftime("%b %-d") for d in leads),
			"schedule_url": base + "/music/me",
			"availability_url": base + "/music/availability",
		}
	return out


# Seconds between lineup emails. The mail provider (Zoho) blocks the account
# when many messages go out at once, so the job spaces them out.
LINEUP_EMAIL_GAP_SECONDS = 15


def _enqueue_lineup_emails(month, year, **kw):
	"""Background job (long queue: the pauses can add up to several minutes)."""
	frappe.enqueue(send_lineup_emails, queue="long", timeout=3600, month=month, year=year, **kw)


def send_lineup_emails(month, year, only=None, gap=None):
	"""Email each person on the lineup their slots for the month (sent now, not
	queued), one at a time with a pause between. `only` limits it to some email
	addresses. If the provider refuses (a sending block), the rest are left
	unsent instead of hammering it. Returns what was sent."""
	import time

	gap = LINEUP_EMAIL_GAP_SECONDS if gap is None else gap
	todo = [(e, a) for e, a in lineup_emails(month, year).items() if not only or e in only]
	sent, failed, skipped = [], [], []
	for i, (email, args) in enumerate(todo):
		if i and gap:
			time.sleep(gap)
		try:
			frappe.sendmail(
				recipients=[email],
				subject=f"Music team lineup for {month} {args['year']} is published",
				template="music_lineup_published",
				args=args,
				now=True,
			)
			sent.append(email)
		except Exception as e:
			failed.append(email)
			frappe.log_error(frappe.get_traceback(), f"Music lineup email failed: {email}")
			if "5.4.6" in str(e) or "Unusual sending activity" in str(e):
				skipped = [x for x, _a in todo[i + 1:]]
				frappe.log_error(
					f"The mail provider blocked sending. Not sent: {', '.join(failed + skipped)}",
					f"Music lineup emails stopped ({month} {year})",
				)
				break
		frappe.db.commit()  # keep each Email Queue row even if the job stops later
	return {"sent": sent, "failed": failed, "skipped": skipped}


@frappe.whitelist()
def resend_lineup_emails(month, year):
	"""Music Team Leader: email the published lineup to everyone on it again."""
	perms.require_music_leader()
	if frappe.db.get_value("Ministry Schedule", {"month": month, "year": int(year)}, "status") != "Published":
		frappe.throw("Publish the lineup first.")
	_enqueue_lineup_emails(month, year)
	return {"ok": True, "people": len(lineup_emails(month, year))}


@frappe.whitelist()
def unpublish_month(month, year):
	perms.require_music_leader()
	name = frappe.db.get_value("Ministry Schedule", {"month": month, "year": int(year)})
	if name:
		doc = frappe.get_doc("Ministry Schedule", name)
		doc.status, doc.published_on = "Draft", None
		doc.save(ignore_permissions=True)
	_emit("schedule_published", {"month": month, "year": year})
	return {"ok": True}


@frappe.whitelist()
def generate_month(month, year, publish=0, allow_open=0):
	"""Draft a month: create the schedule, auto-assign every empty slot, optionally publish."""
	perms.require_music_leader()
	doc, fills = _auto_assign(month, int(year))
	out = {"ok": True, "filled": len(fills), "schedule": doc.name}
	if cint(publish):
		out.update(publish_month(month, year, allow_open))
	_emit("assignment_set", {"auto": True, "month": month, "year": year})
	return out


def _email_member(member, subject, html):
	email = frappe.db.get_value("Church Member", member, "email_address")
	if not email:
		return
	try:
		# Sent now: the site's scheduler (which flushes queued mail) may be off.
		frappe.sendmail(recipients=[email], subject=subject, message=html, now=True)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Music team email failed")


# ---------------------------------------------------------------------------
# Member flows: accept, undo, decline with auto-fill
# ---------------------------------------------------------------------------


def _row(row_name):
	row = frappe.db.get_value(
		"Ministry Schedule Assignment", row_name,
		["name", "parent", "member", "member_name", "sunday_date", "service_time", "music_role", "confirmed"],
		as_dict=True,
	)
	if not row:
		frappe.throw("That slot no longer exists — the lineup may have changed.")
	return row


def _require_self_or_leader(member):
	if perms.is_music_leader():
		return
	own = perms.own_member()
	if not own or own != member:
		frappe.throw("You can only act on your own slots.", frappe.PermissionError)


@frappe.whitelist()
def unconfirm_assignment(row_name):
	"""Undo an accept."""
	row = _row(row_name)
	_require_self_or_leader(row.member)
	frappe.db.set_value("Ministry Schedule Assignment", row_name, {"confirmed": 0, "confirmed_on": None})
	_emit("assignment_confirmed", {"row_name": row_name, "member": row.member})
	return {"ok": True}


@frappe.whitelist()
def preview_decline(row_name):
	"""Who would take this slot if the member declines now."""
	row = _row(row_name)
	_require_self_or_leader(row.member)
	d = getdate(row.sunday_date)
	occ = (d, _svc(row.service_time))
	ctx = Ctx(d, d)
	auto = ctx.settings["auto_fill_on_decline"] and not led_by(d, ctx.settings)
	cand = ctx.best(row.music_role, occ, exclude={row.member}) if auto else None
	return {"auto_fill": auto, "candidate": cand}


@frappe.whitelist()
def decline_slot(row_name, reason=""):
	"""Decline a slot. With auto-fill on, the best available member with the same
	role takes it at once; otherwise (or if nobody is free) the slot opens up."""
	row = _row(row_name)
	_require_self_or_leader(row.member)
	d = getdate(row.sunday_date)
	svc = _svc(row.service_time)
	occ = (d, svc)
	if d < getdate():
		frappe.throw("This service has already happened.")

	dec = frappe.get_doc({
		"doctype": "Schedule Decline", "schedule": row.parent, "sunday_date": d, "service_time": svc,
		"music_role": row.music_role, "member": row.member, "member_name": row.member_name or _full_name(row.member),
		"reason": reason or "", "status": "open", "declined_at": now_datetime(),
	})
	dec.insert(ignore_permissions=True)

	ctx = Ctx(d, d)
	ctx.served.get(occ, {}).pop(row.member, None)
	cand = ctx.best(row.music_role, occ, exclude={row.member}) if ctx.settings["auto_fill_on_decline"] and not led_by(d, ctx.settings) else None
	doc = frappe.get_doc("Ministry Schedule", row.parent)
	target = next((r for r in doc.assignments if r.name == row.name), None)
	who = _full_name(row.member)
	label = f"{row.music_role} · {_fmt_date(d)} {svc}"
	if cand and target:
		target.update({"member": cand["member"], "member_name": cand["full_name"], "confirmed": 0, "confirmed_on": None,
		               "auto_filled_from": row.member, "auto_filled_from_name": who})
		pass_on_extras(doc, d, svc, heir=cand["member"])
		doc.save(ignore_permissions=True)
		frappe.db.set_value("Schedule Decline", dec.name, "status", "filled")
		alert_members([cand["member"]], f"You're filling in: {label}",
		              f"{who} can't make it, so the slot went to you. Please accept or decline.", "auto_fill", "/music/me")
		_email_member(cand["member"], f"Fill-in request — {label}",
		              f"<p>{frappe.utils.escape_html(who)} can't make <b>{label}</b>, and you were picked to fill in.</p>"
		              f"<p><a href=\"{frappe.utils.get_url()}/church_management#/music/me\">Open My Schedule</a> to accept or decline.</p>")
		alert_leaders(d, f"{who} declined {label}", f"{cand['full_name']} was picked to fill in{': ' + reason if reason else ''}.", "auto_fill")
		result = {"ok": True, "filled_by": cand}
	else:
		if target:
			doc.remove(target)
			pass_on_extras(doc, d, svc)
			doc.save(ignore_permissions=True)
		alert_leaders(d, f"Open slot: {label}", f"{who} declined{': ' + reason if reason else ''}. {'Nobody was picked, since ' + led_by(d) + ' leads that Sunday' if led_by(d) else 'Nobody free was found'} — assign someone.", "open_slot")
		result = {"ok": True, "filled_by": None}
	_emit("decline_created", {"sunday_date": str(d), "service_time": svc, "music_role": row.music_role})
	return result


# ---------------------------------------------------------------------------
# Member dashboard
# ---------------------------------------------------------------------------


def _own_member():
	return perms.own_member()


def _group_by_service(rows):
	groups = {}
	for r in rows:
		groups.setdefault((r.sunday_date, r.service_time), []).append(r)
	return list(groups.values())


def _lineup_flags(dates):
	"""Swaps and declines on these Sundays, keyed by (date, service, role, member)."""
	out = {"swapped": {}, "pending": {}, "declined": {}}
	if not dates:
		return out
	for w in frappe.get_all(
		"Music Swap Request", filters={"sunday_date": ["in", dates], "status": ["in", ["applied", "pending"]]},
		fields=["sunday_date", "service_time", "music_role", "from_member", "from_member_name", "to_member", "to_member_name", "status"],
		order_by="creation",
	):
		svc = _svc(w.service_time)
		if w.status == "applied":
			out["swapped"][(str(w.sunday_date), svc, w.music_role, w.to_member)] = w.from_member_name or _full_name(w.from_member)
		else:
			out["pending"][(str(w.sunday_date), svc, w.music_role, w.from_member)] = w.to_member_name or _full_name(w.to_member)
	for dcl in frappe.get_all(
		"Schedule Decline", filters={"sunday_date": ["in", dates], "status": "open"},
		fields=["sunday_date", "service_time", "music_role", "member", "member_name"], order_by="declined_at",
	):
		out["declined"][(str(dcl.sunday_date), _svc(dcl.service_time), dcl.music_role)] = dcl.member_name or _full_name(dcl.member)
	return out


def _member_photos(members):
	"""{member: profile photo URL} through the login linked by email."""
	if not members:
		return {}
	emails = dict(frappe.get_all("Church Member", filters={"name": ["in", list(members)], "email_address": ["is", "set"]},
	                             fields=["name", "email_address"], as_list=True))
	if not emails:
		return {}
	imgs = dict(frappe.get_all("User", filters={"name": ["in", list(emails.values())], "user_image": ["is", "set"]},
	                           fields=["name", "user_image"], as_list=True))
	small = small_photos(imgs.values())
	return {m: small[imgs[e]] for m, e in emails.items() if imgs.get(e)}


def small_photos(urls):
	"""{photo URL: its thumbnail, or itself when it has none}, for avatars."""
	urls = {u for u in urls if u}
	if not urls:
		return {}
	thumbs = dict(frappe.get_all("File", filters={"file_url": ["in", list(urls)], "thumbnail_url": ["is", "set"]},
	                             fields=["file_url", "thumbnail_url"], as_list=True))
	return {u: thumbs.get(u) or u for u in urls}


@frappe.whitelist()
def get_my_dashboard(member=None):
	"""Everything for My Schedule: stats, upcoming services with lineup and setlist."""
	perms.require_music_access()
	own = _own_member()
	if member and member != own and not perms.is_music_leader():
		frappe.throw("Not permitted.", frappe.PermissionError)
	member = member or own
	if not member:
		return {"member": None}
	today = getdate()
	horizon = add_days(today, 120)
	ctx = Ctx(today, horizon)
	me = next((m for m in ctx.members if m["name"] == member), None) or {
		"name": member, "full_name": _full_name(member), "roles": [], "preferred_role": None, "since": None,
	}
	nxt = today if today.weekday() == 6 else today + timedelta(days=(6 - today.weekday()))
	stats = ctx.stats(member, (nxt, "Morning"))

	mine = sorted(
		[r for r in ctx.rows if r.member == member and r.sunday_date >= today],
		key=lambda r: (r.sunday_date, SERVICES.index(r.service_time)),
	)
	# Services this member led in the last three weeks: they log attendance there.
	led_recent = sorted(
		[r for r in ctx.rows if r.member == member and r.music_role == perms.LEAD_ROLE
		 and add_days(today, -21) <= r.sunday_date < today],
		key=lambda r: (r.sunday_date, SERVICES.index(r.service_time)), reverse=True,
	)
	dates = sorted({str(r.sunday_date) for r in mine + led_recent})
	from church_management.api.songs import setlists_for_dates

	setlists = setlists_for_dates(dates)
	info = {}
	if dates:
		for s in frappe.get_all(
			"Sunday Service Info",
			filters={"sunday_date": ["in", dates], "parenttype": "Ministry Schedule", "parentfield": "sundays"},
			fields=["parent", "sunday_date", "theme", "sermon_title", *ALL_PLAN_FIELDS],
		):
			info[str(s.sunday_date)] = s
	status_by_sched = dict(frappe.get_all(
		"Ministry Schedule", filters={"name": ["in", list({r.parent for r in mine + led_recent}) or ["-"]]},
		fields=["name", "status"], as_list=True,
	))
	settings = ctx.settings
	# The services this member leads (Manage Sunday shows on those cards only; songs and practice are per service).
	lead_services = {(str(r.sunday_date), _svc(r.service_time)) for r in ctx.rows if r.member == member and r.music_role == perms.LEAD_ROLE}
	flags = _lineup_flags(dates)
	led_days = led_map(dates, settings)
	photos = _member_photos({x.member for r in mine + led_recent for x in ctx.slots.get((r.sunday_date, r.service_time), {}).values() if x.member})

	def card(r):
		occ = (r.sunday_date, r.service_time)
		si = info.get(str(r.sunday_date)) or {}
		leading = r.music_role == perms.LEAD_ROLE
		lineup = []
		here = ctx.slots.get(occ, {})
		for role, n in slot_keys(settings, r.service_time, here.keys()):
			x = here.get((role, n))
			if r.sunday_date in led_days and not x:
				continue  # the department knows its own team
			lg = ctx.logs.get((x.member, r.sunday_date, r.service_time)) if x and x.member else None
			lineup.append({
				"role": role,
				"slot_no": n,
				"label": slot_label(role, n, settings, r.service_time),
				"member": x.member if x else None,
				"member_name": ctx.name_of(x.member, x.member_name) if x else None,
				"guest": _guest(x),
				"status": ("accepted" if x.confirmed else "assigned") if x and x.member else "open",
				"is_me": bool(x and x.member == member),
				"attendance": lg.outcome if (lg and leading) else None,
				"image": photos.get(x.member) if x and x.member else None,
				# What happened to the slot: swapped in, filling in for a decline,
				# a swap still being asked, or a decline that left it open.
				"swapped_from": flags["swapped"].get((str(r.sunday_date), r.service_time, role, x.member)) if x and x.member else None,
				"covering_for": (x.auto_filled_from_name or None) if x and x.member else None,
				"swap_pending_to": flags["pending"].get((str(r.sunday_date), r.service_time, role, x.member)) if x and x.member else None,
				"declined_by": None if x and x.member else flags["declined"].get((str(r.sunday_date), r.service_time, role)),
			})
		return {
			"row_name": r.name,
			"date": str(r.sunday_date),
			"date_label": _fmt_date(r.sunday_date),
			"service": r.service_time,
			"time": settings["service_times"][r.service_time],
			"role": r.music_role,
			"role_label": slot_label(r.music_role, cint(r.slot_no) or 1, settings, r.service_time),
			"status": "accepted" if r.confirmed else "assigned",
			"auto_filled_from_name": r.auto_filled_from_name,
			"published": status_by_sched.get(r.parent) == "Published",
			"led_by": led_days.get(r.sunday_date, ""),
			"theme": si.get("theme") or "",
			"sermon_title": si.get("sermon_title") or "",
			**plan_of(si, r.service_time),
			"setlist": setlists.get((str(r.sunday_date), _svc(r.service_time))),
			"lineup": lineup,
			"leading": leading,
			"can_plan": (str(r.sunday_date), _svc(r.service_time)) in lead_services,
			"is_past": r.sunday_date < today,
		}

	# One card per service: extra duties (Devotion, Laptop) ride on the main slot.
	services = []
	for occ_rows in _group_by_service(mine):
		main = next((r for r in occ_rows if not is_extra(r.music_role)), occ_rows[0])
		c = card(main)
		c["extras"] = [
			{"row_name": r.name, "role": r.music_role, "status": "accepted" if r.confirmed else "assigned"}
			for r in occ_rows if r is not main
		]
		services.append(c)
	led = [card(r) for r in led_recent]

	team = []
	for m in ctx.members:
		st = ctx.stats(m["name"], (nxt, "Morning"))
		team.append({"name": m["name"], "full_name": m["full_name"], "image": m["image"], "needs_rest": st["needs_rest"],
		             "streak": st["streak"], "recent_load": st["recent_load"]})
	team.sort(key=lambda t: (-t["recent_load"], t["full_name"]))

	unav = [
		{"name": u.name, "from_date": str(u.from_date), "to_date": str(u.to_date), "kind": u.kind, "reason": u.reason}
		for u in sorted(ctx.unavail.get(member, []), key=lambda u: u.from_date) if u.to_date >= today
	]
	return {
		"member": me,
		"stats": stats,
		"threshold": ctx.threshold,
		"services": services,
		"led_recent": led,
		"team": team,
		"unavailability": unav,
		"all_roles": [
			r for r in settings["all_roles"]
			if not (r == perms.LEAD_ROLE and lead_not_allowed(me.get("gender")))
		],
	}


# ---------------------------------------------------------------------------
# Team KPIs and attendance
# ---------------------------------------------------------------------------


@frappe.whitelist()
def get_team_kpis():
	perms.require_music_leader()
	today = getdate()
	ctx = Ctx(today, today)
	nxt = today if today.weekday() == 6 else today + timedelta(days=(6 - today.weekday()))
	out = []
	for m in ctx.members:
		st = ctx.stats(m["name"], (nxt, "Morning"))
		un = ctx.unavailable(m["name"], today)
		upcoming = [
			{"date": str(u.from_date), "to_date": str(u.to_date), "kind": u.kind, "reason": u.reason, "name": u.name}
			for u in ctx.unavail.get(m["name"], []) if u.to_date >= today
		]
		recent = [
			{"row_name": r.name, "date": str(r.sunday_date), "service": r.service_time, "role": r.music_role,
			 "attendance": (ctx.logs.get((m["name"], r.sunday_date, r.service_time)) or {}).get("outcome")}
			for r in sorted(ctx.rows, key=lambda r: (r.sunday_date, r.service_time), reverse=True)
			if r.member == m["name"] and r.sunday_date <= today
		][:6]
		out.append({**m, **st, "on_leave": bool(un), "unavailability": upcoming, "recent_slots": recent})
	return {"members": out, "threshold": ctx.threshold}


@frappe.whitelist()
def log_attendance(member, sunday_date, service_time, outcome, notes="", music_role=None):
	perms.require_lead_or_leader(sunday_date, service_time)
	if outcome not in OUTCOMES:
		frappe.throw("Unknown outcome.")
	d = getdate(sunday_date)
	svc = _svc(service_time)
	name = frappe.db.get_value("Music Attendance Log", {"member": member, "sunday_date": d, "service_time": svc})
	doc = frappe.get_doc("Music Attendance Log", name) if name else frappe.new_doc("Music Attendance Log")
	doc.update({"member": member, "sunday_date": d, "service_time": svc, "outcome": outcome,
	            "notes": notes or "", "logged_by": frappe.session.user})
	if music_role:
		doc.music_role = music_role
	doc.save(ignore_permissions=True) if name else doc.insert(ignore_permissions=True)
	if outcome in ("no_show", "neglected"):
		alert(_leader_users(), f"{_full_name(member)} missed {_fmt_date(d)} {svc}",
		      notes or "Logged as " + outcome.replace("_", "-"), "attendance", "/music/team")
	_emit("attendance_logged", {"member": member})
	return {"ok": True}


@frappe.whitelist()
def clear_attendance(member, sunday_date, service_time):
	perms.require_lead_or_leader(sunday_date, service_time)
	name = frappe.db.get_value("Music Attendance Log", {"member": member, "sunday_date": getdate(sunday_date), "service_time": _svc(service_time)})
	if name:
		frappe.delete_doc("Music Attendance Log", name, ignore_permissions=True)
	_emit("attendance_logged", {"member": member})
	return {"ok": True}


# ---------------------------------------------------------------------------
# Members without accounts: create now, link a login later
# ---------------------------------------------------------------------------


def placeholder_matches(first_name, nickname=None, exclude=None):
	"""Placeholder music members (MT-####, no login) who may be this person: their
	first name or nickname equals, or is the start of, the person's first name
	(any word of it) or nickname ("Ben" for Benjamin). Each comes with roles
	and upcoming slots."""
	keys = {w for w in (first_name or "").lower().split() if len(w) >= 2}
	if (nickname or "").strip():
		keys.add(nickname.strip().lower())
	if not keys:
		return []
	rows = frappe.db.sql(
		"""select name, firstname, lastname, nickname, envelope_number, email_address
		from `tabChurch Member` where envelope_number like 'MT-%%'""",
		as_dict=True,
	)
	out = []
	today = getdate()
	for r in rows:
		if r.name == exclude or (r.email_address and frappe.db.exists("User", r.email_address)):
			continue
		names = {(r.nickname or "").strip().lower(), (r.firstname or "").strip().lower()} - {""}
		if not any(n == k or (min(len(n), len(k)) >= 3 and (k.startswith(n) or n.startswith(k))) for n in names for k in keys):
			continue
		slots = frappe.db.sql(
			"""select sunday_date, service_time, music_role from `tabMinistry Schedule Assignment`
			where member = %s and sunday_date >= %s order by sunday_date""",
			(r.name, today), as_dict=True,
		)
		out.append({
			"name": r.name,
			"full_name": display_name(r.firstname, r.lastname, r.nickname),
			"envelope_number": r.envelope_number,
			"roles": frappe.get_all("Music Role Preference", filters={"parent": r.name, "parenttype": "Church Member"}, pluck="music_team_tag"),
			"upcoming": [{"date": str(x.sunday_date), "service": x.service_time, "role": x.music_role} for x in slots],
		})
	return out


def _next_placeholder_envelope():
	last = frappe.db.sql(
		"""select envelope_number from `tabChurch Member` where envelope_number like 'MT-%%'
		order by cast(substring(envelope_number, 4) as unsigned) desc limit 1"""
	)
	n = int(last[0][0][3:]) + 1 if last and last[0][0][3:].isdigit() else 1
	return f"MT-{n:04d}"


def _set_roles(cm, roles, preferred=None):
	valid = set(frappe.get_all("Music Team Tag", pluck="name"))
	roles = [r for r in dict.fromkeys(roles or []) if r in valid]
	if perms.LEAD_ROLE in roles and lead_not_allowed(cm.get("gender")):
		frappe.throw(f"{perms.LEAD_ROLE} is for male members only.")
	levels = {p.music_team_tag: p.skill_level for p in cm.music_role_preference or []}
	keep = [t.music_team_tag for t in cm.music_team_tag or [] if t.music_team_tag in HIDDEN_ROLES | {"Devotion"}]
	cm.set("music_team_tag", [{"music_team_tag": t} for t in dict.fromkeys(keep + roles)])
	cm.set("music_role_preference", [
		{"music_team_tag": r, "skill_level": levels.get(r) or "3", "preferred": 1 if r == preferred else 0}
		for r in roles
	])


@frappe.whitelist()
def search_church_members(q):
	"""Church members by name or envelope (to add an existing member to the team)."""
	perms.require_music_leader()
	q = (q or "").strip()
	if len(q) < 2:
		return []
	like = f"%{q}%"
	rows = frappe.db.sql(
		"""select name, firstname, lastname, envelope_number, email_address,
		  exists(select 1 from `tabMusic Role Preference` p where p.parent = cm.name) as on_team
		from `tabChurch Member` cm
		where concat_ws(' ', firstname, lastname) like %(l)s or envelope_number like %(l)s
		order by firstname limit 12""",
		{"l": like}, as_dict=True,
	)
	admins = perms.admin_users()
	rows = [r for r in rows if not (r.email_address and r.email_address in admins)]
	photos = _member_photos([r.name for r in rows])
	for r in rows:
		r["full_name"] = ((r.firstname or "") + " " + (r.lastname or "")).strip()
		r["image"] = photos.get(r.name)
	return rows


@frappe.whitelist()
def create_music_member(first_name=None, last_name=None, roles=None, preferred=None,
                        contact_number=None, email=None, church_member=None):
	"""Add someone to the music team without an account. Pick an existing Church
	Member, or create a placeholder record (envelope MT-####) to merge later."""
	perms.require_music_leader()
	roles = _parse(roles, []) or []
	if not roles:
		frappe.throw("Pick at least one role.")
	if church_member:
		cm = frappe.get_doc("Church Member", church_member)
		if cm.email_address and cm.email_address in perms.admin_users():
			frappe.throw("Administrators aren't part of the music team.")
	else:
		if not (first_name or "").strip():
			frappe.throw("First name is required.")
		dup = frappe.db.sql(
			"""select name from `tabChurch Member` where lower(trim(firstname)) = %s and lower(trim(ifnull(lastname, ''))) = %s limit 1""",
			((first_name or "").strip().lower(), (last_name or "").strip().lower()),
		)
		if dup:
			frappe.throw(f"A church member named {first_name} {last_name or ''} already exists ({dup[0][0]}). Search and pick them instead.")
		cm = frappe.new_doc("Church Member")
		cm.envelope_number = _next_placeholder_envelope()
		cm.firstname = first_name.strip()
		cm.lastname = (last_name or "").strip()
	if contact_number:
		cm.contact_number = contact_number
	if email and not cm.email_address:
		cm.email_address = email.strip().lower()
	_set_roles(cm, roles, preferred)
	if cm.is_new():
		cm.insert(ignore_permissions=True)
	else:
		cm.save(ignore_permissions=True)
	_emit("roles_updated", {"member": cm.name})
	return {"ok": True, "member": cm.name}


@frappe.whitelist()
def update_music_member(member, patch):
	perms.require_music_leader()
	patch = _parse(patch, {}) or {}
	cm = frappe.get_doc("Church Member", member)
	for src, dst in (("first_name", "firstname"), ("last_name", "lastname"), ("contact_number", "contact_number"), ("nickname", "nickname")):
		if src in patch:
			cm.set(dst, (patch[src] or "").strip())
	if "gender" in patch:
		if patch["gender"] not in ("", None, "Male", "Female"):
			frappe.throw("Gender must be Male or Female.")
		cm.gender = patch["gender"] or ""
		if lead_not_allowed(cm.gender) and "roles" not in patch:
			_set_roles(cm, [p.music_team_tag for p in cm.music_role_preference or [] if p.music_team_tag != perms.LEAD_ROLE],
			           next((p.music_team_tag for p in cm.music_role_preference or [] if p.preferred and p.music_team_tag != perms.LEAD_ROLE), None))
	if "email" in patch:
		email = (patch["email"] or "").strip().lower()
		if email and frappe.db.exists("Church Member", {"email_address": email, "name": ["!=", member]}):
			frappe.throw(f"{email} already belongs to another church member.")
		cm.email_address = email
	if "roles" in patch:
		_set_roles(cm, patch["roles"], patch.get("preferred"))
	elif "preferred" in patch:
		for p in cm.music_role_preference or []:
			p.preferred = 1 if p.music_team_tag == patch["preferred"] else 0
	cm.save(ignore_permissions=True)
	if "nickname" in patch:
		sync_member_name(member)
	_emit("roles_updated", {"member": member})
	return {"ok": True}


def sync_member_name(member):
	"""Refresh the display name stored on this member's assignments."""
	frappe.db.sql(
		"update `tabMinistry Schedule Assignment` set member_name = %s where member = %s",
		(_full_name(member), member),
	)


@frappe.whitelist()
def set_my_roles(roles, preferred=None):
	"""A member updates the roles they can play (and their preferred one)."""
	perms.require_music_access()
	if perms.is_admin():
		frappe.throw("Administrators aren't part of the music team.")
	own = _own_member()
	if not own:
		frappe.throw("Your account isn't linked to a church member yet. Ask a music leader.")
	cm = frappe.get_doc("Church Member", own)
	roles = _parse(roles, []) or []
	if not roles:
		frappe.throw("Keep at least one role.")
	_set_roles(cm, roles, preferred if preferred in roles else None)
	cm.save(ignore_permissions=True)
	_emit("roles_updated", {"member": own})
	return {"ok": True}


@frappe.whitelist()
def remove_music_member(member):
	"""Take someone off the music team (keeps their church record and history)."""
	perms.require_music_leader()
	cm = frappe.get_doc("Church Member", member)
	cm.set("music_role_preference", [])
	cm.set("music_team_tag", [])
	cm.save(ignore_permissions=True)
	_emit("roles_updated", {"member": member})
	return {"ok": True}


@frappe.whitelist()
def invite_music_member(member, email):
	"""Give a no-login member an account: sets their email, creates the user with
	the Music Team Member role and emails a temporary password."""
	perms.require_music_leader()
	from church_management.api.music_team import provision_music_user

	email = (email or "").strip().lower()
	if not email or "@" not in email:
		frappe.throw("Enter a valid email address.")
	other = frappe.db.get_value("Church Member", {"email_address": email, "name": ["!=", member]})
	if other:
		frappe.throw(f"{email} already belongs to church member {other}. Merge the two records instead.")
	cm = frappe.get_doc("Church Member", member)
	cm.email_address = email
	cm.save(ignore_permissions=True)
	user, created = provision_music_user(email, cm.firstname, cm.lastname)
	_emit("roles_updated", {"member": member})
	return {"ok": True, "user": user, "created": created}


@frappe.whitelist()
def merge_music_member(source, target):
	"""Merge a placeholder music member into the real Church Member record: roles
	and contact details carry over, and every link (assignments, declines, leave,
	logs) moves to `target`."""
	perms.require_music_leader()
	if source == target:
		frappe.throw("Pick a different record to merge into.")
	src = frappe.get_doc("Church Member", source)
	if not (src.envelope_number or "").startswith("MT-"):
		frappe.throw("Only music-team placeholder records (MT-####) can be merged away.")
	tgt = frappe.get_doc("Church Member", target)
	roles = list(dict.fromkeys([p.music_team_tag for p in tgt.music_role_preference or []] +
	                           [p.music_team_tag for p in src.music_role_preference or []]))
	preferred = next((p.music_team_tag for p in tgt.music_role_preference or [] if p.preferred), None) or \
		next((p.music_team_tag for p in src.music_role_preference or [] if p.preferred), None)
	for f in ("email_address", "contact_number", "birthday", "nickname", "gender"):
		if not tgt.get(f) and src.get(f):
			tgt.set(f, src.get(f))
	if lead_not_allowed(tgt.get("gender")):
		roles = [r for r in roles if r != perms.LEAD_ROLE]
	_set_roles(tgt, roles, preferred)
	merging = f"Merged music placeholder {source} into {target}"
	with member_log.through(merging):
		tgt.save(ignore_permissions=True)
	# Move links, then drop the placeholder. Where both answered for an activity, the real record's answer stays.
	answered = frappe.get_all("Music Activity Reply", filters={"member": target}, pluck="activity")
	if answered:
		frappe.db.delete("Music Activity Reply", {"member": source, "activity": ["in", answered]})
	for doctype, field in (
		("Ministry Schedule Assignment", "member"), ("Ministry Schedule Assignment", "auto_filled_from"),
		("Schedule Decline", "member"), ("Member Unavailability", "member"), ("Music Attendance Log", "member"),
		("Music Swap Request", "from_member"), ("Music Swap Request", "to_member"),
		("Music Team Registration", "matched_church_member"), ("Music Team Registration", "linked_music_member"),
		("Music Team Notification Recipient", "member"), ("Music Team Notification", "sender"),
		("Music Activity Reply", "member"),
	):
		if frappe.db.has_column(doctype, field):
			frappe.db.sql(f"update `tab{doctype}` set `{field}` = %s where `{field}` = %s", (target, source))
	with member_log.through(merging):
		frappe.delete_doc("Church Member", source, ignore_permissions=True, force=True)
	sync_member_name(target)
	_emit("roles_updated", {"member": target})
	return {"ok": True, "member": target}


# ---------------------------------------------------------------------------
# Role assignments (Administrator): who leads the team and who leads worship
# ---------------------------------------------------------------------------

GRANTABLE = ("Music Team Leader", "Worship Leader")


@frappe.whitelist()
def set_music_role(member, role, enabled):
	"""Grant or remove Music Team Leader / Worship Leader for a team member."""
	perms.require_admin()
	if role not in GRANTABLE:
		frappe.throw("Only Music Team Leader and Worship Leader are assigned here.")
	m = next((x for x in _roster() if x["name"] == member), None)
	if not m:
		frappe.throw("Only music team members can be given this role.")
	if not m["user"]:
		frappe.throw(f"{m['full_name']} needs a login first. Invite them from Team & KPIs.")
	if role == "Worship Leader" and cint(enabled) and lead_not_allowed(m.get("gender")):
		frappe.throw("Worship leading is for male members only.")
	user = frappe.get_doc("User", m["user"])
	have = {r.role for r in user.roles or []}
	if cint(enabled):
		for r in ("Music Team Member", role):
			if r not in have:
				user.append("roles", {"role": r})
	else:
		user.roles = [r for r in user.roles if r.role != role]
	user.flags.ignore_permissions = True
	user.save(ignore_permissions=True)
	frappe.clear_cache(user=user.name)
	if cint(enabled):
		what = "lead the music team" if role == "Music Team Leader" else "lead worship"
		alert([user.name], f"You're now a {role}", f"You can {what}. Reopen the app to see your new tools.", "general", "/music/me")
	_emit("roles_updated", {"member": member})
	return {"ok": True}


# ---------------------------------------------------------------------------
# Daily job: draft next month on its release day
# ---------------------------------------------------------------------------


def _mark_drafted(key):
	"""Remember the month drafted. The whole record is saved, not just this field:
	once anything is stored, switches nobody has saved yet would read as off."""
	s = frappe.get_single("Music Team Settings")
	# An unsaved Single fills an empty Time field with "now".
	s.practice_time = frappe.db.get_single_value("Music Team Settings", "practice_time") or None
	s.last_drafted = key
	s.save(ignore_permissions=True)


def daily_rotation_job():
	"""Run once a day by the server's cron (the site's scheduler is off); a month
	is drafted once, so running it again is harmless. Publishing stays manual."""
	s = get_settings_dict()
	if not s["auto_draft"]:
		return
	month, year = _next_month()
	key = f"{month}-{year}"
	if s["last_drafted"] == key or getdate() < _release_date(month, year, s["release_timing"]):
		return
	st = _month_status(month, year)
	if st["status"] == "Published":
		_mark_drafted(key)
		return
	frappe.set_user("Administrator")
	_doc, fills = _auto_assign(month, year)
	_mark_drafted(key)
	alert(_music_leader_users(), f"{month} rotation drafted",
	      f"Auto-assign filled {len(fills)} slot{'s' if len(fills) != 1 else ''}. Review and publish it.", "rotation", "/music/lineup")
	frappe.db.commit()
