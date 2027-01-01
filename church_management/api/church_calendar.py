"""Church calendar endpoints.

`get_calendar` is open to guests for the public calendar page. Who sees what:

- the public: public activities of published years, high-level details only
  (title, department, date, time, place). Proposed ones are shown as tentative.
- every signed-in account: published years in full (budget, notes, van…).
- planners: every year, published or not, with conflicts.

Only the Administrator adds, changes or deletes activities
(perms.require_calendar_editor); the pastor decides replacing a service.
"""
import json

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime

from church_management.api import permissions as perms
from church_management.api.gpoa import ACTIVITY_FIELDS, _gpoa_name, published_gpoas
from church_management.church_management import calendar_log
from church_management.church_management import church_calendar as cal

# Proposed activities are public too, marked as tentative.
PUBLIC_STATUSES = ("Proposed", "Confirmed", "Done")
FIRM_STATUSES = ("Confirmed", "Done")
# Never add budget, sponsorship, notes, description, transport or headcount here.
PUBLIC_FIELDS = (
	"name", "title", "department", "status", "start_date", "end_date", "all_day",
	"start_time", "end_time", "venue", "location_details", "service_relation",
)
EDITABLE = (
	"title", "department", "status", "start_date", "end_date", "all_day", "start_time", "end_time",
	"venue", "location_details", "service_relation", "budget", "transport_needed", "headcount",
	"notes", "is_public", "details", "sponsored", "sponsored_by", "pledged_amount",
)
# Music scheduling reads these two by name (api/music_schedule.py), so they
# can be retimed or switched off but not deleted.
MUSIC_SERVICES = ("Morning Worship", "Evening Worship")
MAX_RANGE_DAYS = 400


def _loads(data):
	return json.loads(data) if isinstance(data, str) else (data or {})


def _time_str(v):
	t = cal.to_time(v)
	return t.strftime("%H:%M") if t else None


def _clean(a, fields):
	out = {f: a.get(f) for f in fields}
	for f in ("start_time", "end_time"):
		if f in out:
			out[f] = _time_str(out[f])
	for f in ("start_date", "end_date"):
		if out.get(f):
			out[f] = str(out[f])
	return out


def _services():
	return [
		{**s, "start_time": _time_str(s.start_time), "end_time": _time_str(s.end_time)}
		for s in cal.active_services()
	]


# Which activities the public may see at all (besides being in a published year).
# A declined request to replace a worship service has to be replanned first.
PUBLIC_ONLY = {"is_public": 1, "pastor_approval": ["!=", "Declined"]}


def _holidays(from_date, to_date):
	"""Philippine holidays in the range, from the `holidays` package (an
	ERPNext dependency). Holidays set by yearly proclamation (e.g. the Eid
	dates) are its estimates until the proclamation is out."""
	try:
		import holidays
	except ImportError:
		return []
	ph = holidays.country_holidays("PH", years=range(from_date.year, to_date.year + 1))
	return [{"date": str(d), "name": n} for d, n in sorted(ph.items()) if from_date <= d <= to_date]


def _is_replacing(a):
	"""The pastor approved it, so the worship service gives way that day."""
	return a.service_relation == cal.REPLACES and a.pastor_approval == "Approved" and a.status in FIRM_STATUSES


def _public(a):
	"""What anyone may know about an activity."""
	out = _clean(a, PUBLIC_FIELDS)
	# Whether it is a regular activity, not which rule.
	out["is_regular"] = 1 if a.regular_activity else 0
	if a.service_relation == cal.REPLACES and not _is_replacing(a):
		out["service_relation"] = cal.SEPARATE  # still the pastor's decision
	return out


@frappe.whitelist(allow_guest=True)
def get_calendar(from_date, to_date, include_proposed=1, include_cancelled=0, public=0):
	"""Activities, services and holidays in a date range, plus the activities
	of those years that have no date yet (`undated`, never sent to the
	public). `public=1` gives a signed-in user exactly what the public sees."""
	from_date, to_date = getdate(from_date), getdate(to_date)
	if to_date < from_date or (to_date - from_date).days > MAX_RANGE_DAYS:
		frappe.throw(_("Choose a shorter date range."))

	signed_in = frappe.session.user != "Guest" and not int(public or 0)
	planner = signed_in and perms.has_planning_access()
	services = cal.active_services()
	premises = cal.premises_venues()

	statuses = list(PUBLIC_STATUSES)
	if signed_in and not int(include_proposed):
		statuses.remove("Proposed")
	if planner and int(include_cancelled):
		statuses.append("Cancelled")
	filters = {"status": ["in", statuses]}
	if not planner:
		# Everyone else sees only the years the church has published.
		filters["gpoa"] = ["in", published_gpoas() or [""]]
	if not signed_in:
		filters.update(PUBLIC_ONLY)
	fields = ACTIVITY_FIELDS if signed_in else [*PUBLIC_FIELDS, "pastor_approval", "regular_activity"]
	rows = cal.activities_between(from_date, to_date, filters, fields)

	years = frappe.get_all("GPOA", filters={"year": ["in", list(range(from_date.year, to_date.year + 1))]}, pluck="name")
	in_view = [g for g in years if planner or g in filters["gpoa"][1]]
	undated = cal.undated({**filters, "gpoa": ["in", in_view or [""]]}, fields) if signed_in else []

	# Services replaced (with the pastor's approval) on specific dates.
	replaced = []
	for a in rows:
		if _is_replacing(a):
			for s, d in cal.services_overlapping(a, services):
				replaced.append({"service": s.name, "date": str(d), "by": a.title})

	if planner:
		# Conflicts against every active activity, not only the shown ones.
		active = cal.activities_between(from_date, to_date, {"status": ["in", cal.ACTIVE_STATUSES]})
		for a in rows:
			a["conflicts"] = cal.conflicts_for(a, active, services, premises)

	can_edit = signed_in and perms.can_edit_calendar()

	def full(a):
		return {**_clean(a, ACTIVITY_FIELDS), "conflicts": a.get("conflicts") or [], "can_edit": can_edit}

	view = full if signed_in else _public
	return {
		"activities": [view(a) for a in rows],
		"undated": [view(a) for a in undated],
		"holidays": _holidays(from_date, to_date),
		"services": _services(),
		"replaced": replaced,
		"planner": planner,
		"signed_in": signed_in,
		"can_edit": can_edit,
		"can_see_log": signed_in and perms.is_planning_admin(),
		"published_years": frappe.get_all("GPOA", filters={"calendar_published": 1}, pluck="year", order_by="year asc"),
		# Years that have a GPOA, so planners can add regular activities to them.
		"gpoa_years": frappe.get_all("GPOA", pluck="year", order_by="year asc") if planner else [],
		"departments": frappe.get_all("Department Name", pluck="name", order_by="name asc"),
	}


@frappe.whitelist()
def get_planner_options():
	"""Pickers for the activity form."""
	perms.require_planning_access()
	return {
		"departments": frappe.get_all("Department Name", pluck="name", order_by="name asc"),
		"my_departments": perms.planning_departments(),
		"venues": frappe.get_all("Church Venue", filters={"active": 1}, fields=["name", "on_premises"], order_by="name asc"),
		"services": _services(),
		"is_pastor": perms.is_pastor(),
		"can_edit": perms.can_edit_calendar(),
		"gpoa_years": frappe.get_all("GPOA", pluck="year", order_by="year asc"),
	}


def _apply(doc, data):
	for f in EDITABLE:
		if f in data:
			doc.set(f, data[f] if data[f] != "" else None)


@frappe.whitelist()
def check_activity(data):
	"""Conflicts an activity would have, without saving it."""
	perms.require_planning_access()
	data = _loads(data)
	a = frappe._dict({f: data.get(f) for f in EDITABLE})
	a.name = data.get("name")
	a.status = a.status or "Proposed"
	if not a.start_date:
		return []
	a.end_date = a.end_date or a.start_date
	if a.all_day:
		a.start_time = a.end_time = None
	return cal.check(a)


@frappe.whitelist()
def save_activity(data):
	"""Add or change an activity. One without a `start_date` is still
	tentative and is planned for a `year` instead."""
	perms.require_calendar_editor()
	data = _loads(data)
	doc = frappe.get_doc("Church Activity", data["name"]) if data.get("name") else frappe.new_doc("Church Activity")
	_apply(doc, data)
	if not doc.start_date and data.get("year"):
		doc.gpoa = _gpoa_name(data["year"])
		if not doc.gpoa:
			frappe.throw(_("Start GPOA {0} first, then plan its activities.").format(data["year"]))
	doc.save(ignore_permissions=True)
	return _clean(doc.as_dict(), ACTIVITY_FIELDS)


@frappe.whitelist()
def delete_activity(name):
	perms.require_calendar_editor()
	doc = frappe.get_doc("Church Activity", name)
	doc.delete(ignore_permissions=True)
	return True


@frappe.whitelist()
def pending_approvals():
	"""Activities asking to replace a worship service, for the pastor."""
	perms.require_planning_access()
	rows = frappe.get_all(
		"Church Activity",
		filters={"service_relation": cal.REPLACES, "status": ["in", cal.ACTIVE_STATUSES], "pastor_approval": "Requested"},
		fields=ACTIVITY_FIELDS,
		order_by="start_date asc",
	)
	return [_clean(a, ACTIVITY_FIELDS) for a in rows]


@frappe.whitelist()
def decide_service_replacement(name, decision, remarks=None):
	"""The pastor approves or declines an activity replacing a worship service."""
	perms.require_pastor()
	if decision not in ("Approved", "Declined"):
		frappe.throw(_("Choose Approved or Declined."))
	doc = frappe.get_doc("Church Activity", name)
	if doc.service_relation != cal.REPLACES:
		frappe.throw(_("This activity does not replace a worship service."))
	doc.pastor_approval = decision
	doc.approved_by = frappe.session.user
	doc.approved_on = now_datetime()
	doc.approval_remarks = remarks
	if decision == "Declined" and doc.status == "Confirmed":
		doc.status = "Proposed"
	doc.flags.pastor_decision = True
	with calendar_log.through("Pastor's decision"):
		doc.save(ignore_permissions=True)
	return _clean(doc.as_dict(), ACTIVITY_FIELDS)


@frappe.whitelist()
def add_venue(venue_name, on_premises=0):
	perms.require_planning_access()
	venue_name = (venue_name or "").strip()
	if not venue_name:
		frappe.throw(_("Enter a venue name."))
	existing = frappe.db.get_value("Church Venue", {"venue_name": venue_name}, "name")
	if existing:
		return existing
	return frappe.get_doc({
		"doctype": "Church Venue", "venue_name": venue_name, "on_premises": 1 if int(on_premises) else 0,
	}).insert(ignore_permissions=True).name


# ------------------------------------------------------------------ worship services


def _service_rows():
	rows = frappe.get_all(
		"Worship Service",
		fields=["name", "service_name", "weekday", "start_time", "end_time", "venue", "active"],
		order_by="active desc, start_time asc",
	)
	order = {d: i for i, d in enumerate(("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"))}
	rows.sort(key=lambda s: (not s.active, order.get(s.weekday, 9), str(s.start_time)))
	for s in rows:
		s["start_time"] = _time_str(s.start_time)
		s["end_time"] = _time_str(s.end_time)
		s["locked"] = s.name in MUSIC_SERVICES
	return rows


@frappe.whitelist()
def get_services():
	"""The weekly worship services, for the services editor."""
	perms.require_planning_access()
	return {
		"services": _service_rows(),
		"can_edit": perms.is_planning_admin(),
		"venues": frappe.get_all("Church Venue", filters={"active": 1}, pluck="name", order_by="name asc"),
	}


@frappe.whitelist()
def save_services(services):
	"""Replace the weekly worship services with the list given: rows with a
	`name` are updated, rows without one are added, and services left out
	are deleted (the two the music team uses are switched off instead)."""
	perms.require_planning_admin()
	services = _loads(services)
	if not isinstance(services, list):
		frappe.throw(_("Send a list of services."))

	clean = []
	for s in services:
		label = (s.get("service_name") or "").strip()
		start, end = cal.to_time(s.get("start_time")), cal.to_time(s.get("end_time"))
		if not label:
			frappe.throw(_("Give every service a name."))
		if not (start and end) or end <= start:
			frappe.throw(_("{0}: the end time must be after the start time.").format(label))
		if s.get("weekday") not in cal.WEEKDAYS:
			frappe.throw(_("{0}: choose a day.").format(label))
		clean.append(frappe._dict(
			name=s.get("name"), service_name=label, weekday=s["weekday"], start=start, end=end,
			venue=s.get("venue") or None, active=1 if int(s.get("active", 1) or 0) else 0,
		))

	names = [c.service_name.lower() for c in clean]
	if len(set(names)) != len(names):
		frappe.throw(_("Two services have the same name."))
	active = [c for c in clean if c.active]
	for i, a in enumerate(active):
		for b in active[i + 1:]:
			if a.weekday == b.weekday and a.start < b.end and b.start < a.end:
				frappe.throw(_("{0} and {1} overlap on {2}.").format(a.service_name, b.service_name, a.weekday))

	kept = {c.name for c in clean if c.name}
	for name in frappe.get_all("Worship Service", pluck="name"):
		if name in kept:
			continue
		if name in MUSIC_SERVICES:
			frappe.db.set_value("Worship Service", name, "active", 0)
		else:
			frappe.delete_doc("Worship Service", name, ignore_permissions=True)

	for c in clean:
		if c.name and frappe.db.exists("Worship Service", c.name):
			doc = frappe.get_doc("Worship Service", c.name)
			if c.service_name != doc.service_name:
				if c.name in MUSIC_SERVICES:
					frappe.throw(_("{0} is used by the music team schedule and keeps its name.").format(c.name))
				if frappe.db.exists("Worship Service", c.service_name):
					frappe.throw(_("A service named {0} already exists.").format(c.service_name))
				# Nothing links to a service, so a rename is a fresh record.
				frappe.delete_doc("Worship Service", c.name, ignore_permissions=True)
				doc = frappe.new_doc("Worship Service")
				doc.service_name = c.service_name
		else:
			if frappe.db.exists("Worship Service", c.service_name):
				frappe.throw(_("A service named {0} already exists.").format(c.service_name))
			doc = frappe.new_doc("Worship Service")
			doc.service_name = c.service_name
		doc.weekday = c.weekday
		doc.start_time = c.start.strftime("%H:%M:%S")
		doc.end_time = c.end.strftime("%H:%M:%S")
		doc.venue = c.venue
		doc.active = c.active
		doc.save(ignore_permissions=True)

	# Activities from today on that now overlap a service, so the planner can fix them.
	today = getdate()
	upcoming = cal.activities_between(today, add_days(today, 365), {"status": ["in", cal.ACTIVE_STATUSES]})
	cal.annotate(upcoming)
	clashes = [
		{"name": a.name, "title": a.title, "department": a.department, "start_date": str(a.start_date)}
		for a in upcoming
		if any(c["kind"] == "service" for c in a["conflicts"]) and (a.service_relation or cal.SEPARATE) == cal.SEPARATE
	]
	return {"services": _service_rows(), "clashes": clashes}
