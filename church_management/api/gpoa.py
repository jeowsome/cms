"""GPOA (General Planning of Activities) endpoints for the SPA.

Finance Team, the pastor, Pasig Admin and Administrator plan every
department. Department users (the ones on a department's Donation record)
add and change only their own departments' goals and budget requests.
Activities, and the regular activities that put dates on the calendar, are
the Administrator's only (perms.require_calendar_editor).
"""
import json
from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt, getdate, now_datetime, nowdate

from church_management.api import permissions as perms
from church_management.church_management import calendar_log
from church_management.church_management import church_calendar as cal
from church_management.church_management.doctype.gpoa_budget_request.gpoa_budget_request import NOT_COUNTED

METRICS = ["Attendance", "PRC", "Baptism", "Finance"]

# Disbursement purposes that pay for planned activities, for plan-vs-actual.
REGULAR_PURPOSE = "Regular Activity"
SPECIAL_PURPOSE = "Special Event"

GOAL_FIELDS = ["name", "department", "metric", "target", "actual", "remarks"]
REGULAR_FIELDS = [
	"name", "department", "description", "details", "active", "on_calendar", "frequency", "repeat_every",
	"repeat_unit", "weekday", "weeks_of_month", "start_month", "months", "all_day", "start_time", "end_time", "venue", "service_relation",
	"budget_per_occurrence", "occurrences", "annual_budget", "notes",
]
REQUEST_FIELDS = [
	"name", "department", "area", "description", "amount", "billing", "monthly_amount", "source_of_fund", "priority", "status", "notes",
]
ACTIVITY_FIELDS = cal.ACTIVITY_FIELDS + [
	"gpoa", "regular_activity", "budget", "transport_needed", "headcount", "notes", "details",
	"location_details", "is_public", "approved_by", "approval_remarks",
	"sponsored", "sponsored_by", "pledged_amount",
]


def _loads(data):
	return json.loads(data) if isinstance(data, str) else (data or {})


def _gpoa_name(year):
	return frappe.db.get_value("GPOA", {"year": int(year)}, "name")


def _require_gpoa(name):
	if not name or not frappe.db.exists("GPOA", name):
		frappe.throw(_("GPOA not found."))
	return name


def _scope(rows):
	"""Mark which rows the user may edit, and send times as HH:MM."""
	allowed = perms.planning_departments()
	for r in rows:
		r["can_edit"] = allowed is None or r.get("department") in allowed
		for f in ("start_time", "end_time"):
			if f in r:
				t = cal.to_time(r[f])
				r[f] = t.strftime("%H:%M") if t else None
		for f in ("start_date", "end_date"):
			if r.get(f):
				r[f] = str(r[f])
	return rows


def _label(r):
	"""Add how often (repeat_label) and on which days (repeat_when) in words."""
	r["repeat_label"] = cal.rule_label(r)
	r["repeat_when"] = cal.rule_when(r)
	return r


# ------------------------------------------------------------------ overview


@frappe.whitelist()
def get_years():
	perms.require_planning_access()
	return {
		"years": frappe.get_all("GPOA", fields=["name", "year", "status"], order_by="year asc"),
		"can_create": perms.is_planning_admin(),
	}


def _departments():
	return frappe.get_all("Department Name", pluck="name", order_by="name asc")


def _collections_total(year):
	return flt(frappe.db.sql(
		"""select sum(all_grand_total) from `tabCollection`
		where docstatus = 1 and year(`date`) = %s""",
		int(year),
	)[0][0])


def _spent_by_department(year):
	"""Claimed and committed activity spending per department in a year,
	from disbursements whose purpose is Regular Activity or Special Event."""
	from church_management.church_management import finance as fin

	out = defaultdict(lambda: {"regular": 0.0, "special": 0.0})
	try:
		lines = fin.collect_lines(year=int(year), include_cancelled=False)
	except Exception:
		frappe.log_error(title="GPOA: could not read disbursements")
		return {}
	for ln in lines:
		if not ln.counted or ln.year != int(year):
			continue
		if ln.purpose == REGULAR_PURPOSE:
			out[ln.department or "—"]["regular"] += flt(ln.amount)
		elif ln.purpose == SPECIAL_PURPOSE:
			out[ln.department or "—"]["special"] += flt(ln.amount)
	return dict(out)


def _planned_by_department(gpoa):
	out = defaultdict(lambda: {"regular": 0.0, "scheduled": 0.0, "requests": 0.0})
	if not gpoa:
		return {}
	for r in frappe.get_all("GPOA Regular Activity", filters={"gpoa": gpoa, "active": 1}, fields=["department", "annual_budget"]):
		out[r.department]["regular"] += flt(r.annual_budget)
	# Generated dates carry their rule's budget, which is already in "regular".
	for a in frappe.get_all(
		"Church Activity",
		filters={"gpoa": gpoa, "status": ["!=", "Cancelled"], "regular_activity": ["is", "not set"]},
		fields=["department", "budget"],
	):
		out[a.department]["scheduled"] += flt(a.budget)
	for b in frappe.get_all("GPOA Budget Request", filters={"gpoa": gpoa, "status": ["not in", NOT_COUNTED]}, fields=["department", "amount"]):
		out[b.department]["requests"] += flt(b.amount)
	return dict(out)


def budget_summary(year):
	"""Per department: this year's plan, last year's plan, and what was
	actually spent last year and so far this year."""
	year = int(year)
	this_plan = _planned_by_department(_gpoa_name(year))
	prev_plan = _planned_by_department(_gpoa_name(year - 1))
	spent_prev = _spent_by_department(year - 1)
	spent_now = _spent_by_department(year)
	rows = []
	for d in sorted(set(this_plan) | set(prev_plan) | set(spent_prev) | set(spent_now)):
		p = this_plan.get(d, {"regular": 0, "scheduled": 0, "requests": 0})
		q = prev_plan.get(d, {"regular": 0, "scheduled": 0, "requests": 0})
		sp = spent_prev.get(d, {"regular": 0, "special": 0})
		sn = spent_now.get(d, {"regular": 0, "special": 0})
		rows.append({
			"department": d,
			"regular": p["regular"], "scheduled": p["scheduled"], "requests": p["requests"],
			"activities": p["regular"] + p["scheduled"], "total": p["regular"] + p["scheduled"] + p["requests"],
			"prev_activities": q["regular"] + q["scheduled"], "prev_total": q["regular"] + q["scheduled"] + q["requests"],
			"prev_spent": sp["regular"] + sp["special"], "spent": sn["regular"] + sn["special"],
		})
	return rows


@frappe.whitelist()
def get_gpoa(year):
	"""Everything the planner shows for one year, with last year beside it."""
	perms.require_planning_access()
	year = int(year)
	name = _gpoa_name(year)
	prev = _gpoa_name(year - 1)
	if not name:
		return {"exists": False, "year": year, "prev": prev, "can_create": perms.is_planning_admin()}

	doc = frappe.get_doc("GPOA", name)
	goals = frappe.get_all("GPOA Goal", filters={"gpoa": name}, fields=GOAL_FIELDS)
	prev_goals = frappe.get_all("GPOA Goal", filters={"gpoa": prev}, fields=GOAL_FIELDS) if prev else []
	regular = frappe.get_all(
		"GPOA Regular Activity", filters={"gpoa": name}, fields=REGULAR_FIELDS, order_by="department asc, description asc"
	)
	requests = frappe.get_all(
		"GPOA Budget Request", filters={"gpoa": name}, fields=REQUEST_FIELDS, order_by="department asc, creation asc"
	)
	activities = frappe.get_all(
		"Church Activity",
		filters={"gpoa": name, "regular_activity": ["is", "not set"]},
		fields=ACTIVITY_FIELDS,
		order_by="start_date asc, start_time asc",
		limit_page_length=0,
	)
	# Conflicts are checked against the whole calendar, generated dates included.
	everything = cal.activities_between(f"{year}-01-01", f"{year}-12-31")
	by_name = {a.name: a for a in cal.annotate(everything)}
	for a in activities:
		a["conflicts"] = by_name.get(a.name, {}).get("conflicts", [])
	generated = defaultdict(int)
	for r in frappe.get_all(
		"Church Activity", filters={"gpoa": name, "regular_activity": ["is", "set"]},
		fields=["regular_activity", "count(name) as n"], group_by="regular_activity",
	):
		generated[r.regular_activity] = r.n
	for r in regular:
		r["generated"] = generated.get(r.name, 0)
		_label(r)

	allowed = perms.planning_departments()
	can_edit_calendar = perms.can_edit_calendar()

	def calendar_rows(rows):
		return [{**r, "can_edit": can_edit_calendar} for r in _scope(rows)]

	return {
		"exists": True,
		"year": year,
		"prev": prev,
		"gpoa": {
			"name": doc.name, "year": doc.year, "status": doc.status, "theme": doc.theme, "notes": doc.notes,
			"calendar_published": doc.calendar_published, "published_on": str(doc.published_on or "") or None,
			"published_by": frappe.utils.get_fullname(doc.published_by) if doc.published_by else None,
		},
		"public": public_summary(name),
		"goals": _scope(goals),
		"prev_goals": prev_goals,
		"regular": calendar_rows(regular),
		"requests": _scope(requests),
		"activities": calendar_rows(activities),
		"collections": {"this": _collections_total(year), "prev": _collections_total(year - 1)},
		"budget": budget_summary(year),
		"departments": _departments(),
		"my_departments": allowed,  # None = every department
		"is_admin": allowed is None,
		"can_edit_calendar": can_edit_calendar,
		"metrics": METRICS,
		"venues": frappe.get_all("Church Venue", filters={"active": 1}, fields=["name", "on_premises"], order_by="name asc"),
	}


@frappe.whitelist()
def create_gpoa(year, copy_previous=0):
	"""Start a year's GPOA, empty: departments plan the year's regular
	activities and goals afresh (last year's are shown beside them).
	`copy_previous` is accepted for older pages and ignored."""
	perms.require_planning_admin()
	year = int(year)
	if _gpoa_name(year):
		frappe.throw(_("GPOA {0} already exists.").format(year))
	doc = frappe.get_doc({"doctype": "GPOA", "year": year, "status": "Planning"}).insert(ignore_permissions=True)
	return doc.name


@frappe.whitelist()
def update_gpoa(name, status=None, theme=None, notes=None):
	perms.require_planning_admin()
	doc = frappe.get_doc("GPOA", _require_gpoa(name))
	if status is not None:
		doc.status = status
	if theme is not None:
		doc.theme = theme
	if notes is not None:
		doc.notes = notes
	doc.save(ignore_permissions=True)
	return {"status": doc.status, "theme": doc.theme, "notes": doc.notes}


def public_summary(gpoa):
	"""What the public would see of this year: `shown` in all, of which
	`proposed` are marked tentative. `undated` stay off the public pages until
	they have a date, `hidden` because someone chose so."""
	out = {"shown": 0, "hidden": 0, "proposed": 0, "undated": 0}
	for a in frappe.get_all(
		"Church Activity", filters={"gpoa": gpoa, "status": ["!=", "Cancelled"]},
		fields=["status", "is_public", "pastor_approval", "start_date"], limit_page_length=0,
	):
		if not a.is_public or a.pastor_approval == "Declined":
			out["hidden"] += 1
			continue
		if not a.start_date:
			out["undated"] += 1
			continue
		out["shown"] += 1
		out["proposed"] += a.status == "Proposed"
	return out


@frappe.whitelist()
def set_published(name, published):
	"""Publish (or withdraw) a year's activities: on the public calendar and
	the home page, and for signed-in accounts that don't plan. The public
	never sees budgets, transport, headcount, descriptions or notes."""
	perms.require_planning_admin()
	doc = frappe.get_doc("GPOA", _require_gpoa(name))
	doc.calendar_published = 1 if int(published) else 0
	doc.published_on = now_datetime() if doc.calendar_published else None
	doc.published_by = frappe.session.user if doc.calendar_published else None
	doc.save(ignore_permissions=True)
	return public_summary(doc.name)


def published_gpoas():
	return frappe.get_all("GPOA", filters={"calendar_published": 1}, pluck="name")


# ------------------------------------------------------------------ goals


@frappe.whitelist()
def save_goal(gpoa, department, metric, target=None, actual=None, remarks=None):
	"""Create or update the goal for one department and metric."""
	perms.require_planning_access()
	_require_gpoa(gpoa)
	perms.require_department(department)
	if metric not in METRICS:
		frappe.throw(_("Unknown metric."))
	name = frappe.db.get_value("GPOA Goal", {"gpoa": gpoa, "department": department, "metric": metric})
	doc = frappe.get_doc("GPOA Goal", name) if name else frappe.get_doc(
		{"doctype": "GPOA Goal", "gpoa": gpoa, "department": department, "metric": metric}
	)
	doc.target = flt(target) if target not in (None, "") else None
	doc.actual = flt(actual) if actual not in (None, "") else None
	if remarks is not None:
		doc.remarks = remarks
	doc.save(ignore_permissions=True)
	return {k: doc.get(k) for k in GOAL_FIELDS}


@frappe.whitelist()
def delete_goal_department(gpoa, department):
	"""Remove a department's column from the goals table."""
	perms.require_planning_access()
	perms.require_department(department)
	frappe.db.delete("GPOA Goal", {"gpoa": _require_gpoa(gpoa), "department": department})
	return True


# ------------------------------------------------------------------ rows


def _save_row(doctype, fields, data):
	data = _loads(data)
	perms.require_planning_access()
	_require_gpoa(data.get("gpoa"))
	perms.require_department(data.get("department"))
	if data.get("name"):
		doc = frappe.get_doc(doctype, data["name"])
		perms.require_department(doc.department)  # can't move another dept's row
		if doc.gpoa != data.get("gpoa"):
			frappe.throw(_("This row belongs to another GPOA."))
	else:
		doc = frappe.get_doc({"doctype": doctype, "gpoa": data.get("gpoa")})
	for f in fields:
		if f in ("name", "occurrences", "annual_budget") or f not in data:
			continue
		doc.set(f, data[f])
	doc.save(ignore_permissions=True)
	return _scope([{f: doc.get(f) for f in fields}])[0]


def _delete_row(doctype, name):
	perms.require_planning_access()
	doc = frappe.get_doc(doctype, name)
	perms.require_department(doc.department)
	doc.delete(ignore_permissions=True)
	return True


@frappe.whitelist()
def save_regular(data):
	"""Save a regular activity and put its dates on the calendar straight
	away. The calendar's "+ Activity" sends `year` instead of `gpoa`."""
	perms.require_calendar_editor()
	data = _loads(data)
	if not data.get("gpoa") and data.get("year"):
		data["gpoa"] = _gpoa_name(data["year"])
		if not data["gpoa"]:
			frappe.throw(_("Start GPOA {0} first, then add its regular activities.").format(data["year"]))
	row = _label(_save_row("GPOA Regular Activity", REGULAR_FIELDS, data))
	rule = frappe.get_all("GPOA Regular Activity", filters={"name": row["name"]}, fields=REGULAR_FIELDS)[0]
	g = frappe.db.get_value("GPOA", data["gpoa"], ["name", "year", "status"], as_dict=True)
	sync = _sync_rule(rule, g, _default_from(g))
	row["generated"] = frappe.db.count("Church Activity", {"regular_activity": rule.name})
	return {"row": row, "sync": sync}


@frappe.whitelist()
def delete_regular(name, delete_generated=1):
	perms.require_calendar_editor()
	doc = frappe.get_doc("GPOA Regular Activity", name)
	with calendar_log.through(f"Regular activity deleted: {doc.description}"):
		for a in frappe.get_all("Church Activity", filters={"regular_activity": name}, fields=["name", "status", "start_date"]):
			if int(delete_generated) and a.status in cal.ACTIVE_STATUSES and getdate(a.start_date) >= getdate(nowdate()):
				frappe.delete_doc("Church Activity", a.name, ignore_permissions=True)
			else:
				frappe.db.set_value("Church Activity", a.name, "regular_activity", None, update_modified=False)
	doc.delete(ignore_permissions=True)
	return True


@frappe.whitelist()
def preview_regular(data, year):
	"""Dates a rule would produce, for the form's live preview."""
	perms.require_planning_access()
	rule = frappe._dict(_loads(data))
	year = int(year)
	dates = cal.occurrence_dates(rule, year)
	return {
		"dates": [str(d) for d in dates],
		"label": cal.rule_label(rule),
		"when": cal.rule_when(rule),
		"clashes": _preview_clashes(rule, dates) if rule.get("on_calendar", 1) else [],
	}


def _preview_clashes(rule, dates):
	"""Dates the rule would be skipped on: it overlaps a worship service
	(and is not part of it) or its on-premises venue is taken."""
	if not dates:
		return []
	values = _rule_values(frappe._dict(rule, description=rule.get("description") or "", budget_per_occurrence=0))
	others = [
		a for a in cal.activities_between(dates[0], dates[-1], {"status": ["in", cal.ACTIVE_STATUSES]},
			cal.ACTIVITY_FIELDS + ["regular_activity"])
		if not rule.get("name") or a.regular_activity != rule.get("name")
	]
	services, premises = cal.active_services(), cal.premises_venues()
	out = []
	for d in dates:
		a = {**values, "name": None, "status": "Proposed", "start_date": d, "end_date": d}
		found = cal.conflicts_for(a, [o for o in others if getdate(o.start_date) <= d <= getdate(o.end_date)], services, premises)
		if (values["service_relation"]) == cal.REPLACES:
			found = [c for c in found if c["kind"] != "service"]
		if found:
			out.append({"date": str(d), "message": found[0]["message"]})
	return out


@frappe.whitelist()
def save_budget_request(data):
	return _save_row("GPOA Budget Request", REQUEST_FIELDS, data)


@frappe.whitelist()
def delete_budget_request(name):
	return _delete_row("GPOA Budget Request", name)


# ------------------------------------------------------------------ generate


# Fields a generated date copies from its rule.
SYNCED = ("title", "department", "all_day", "start_time", "end_time", "venue", "service_relation", "budget", "details")


def _default_from(g):
	"""Generate from today on (or from 1 January for a future year): dates
	already past stay as they happened."""
	return max(getdate(f"{g.year}-01-01"), getdate(nowdate()))


def _rule_values(r):
	return {
		"title": r.description,
		"department": r.department,
		"all_day": 1 if r.all_day else 0,
		"start_time": None if (r.all_day or not r.start_time) else r.start_time,
		"end_time": None if (r.all_day or not r.start_time) else r.end_time,  # none = time not set
		"venue": r.venue,
		"service_relation": r.service_relation or cal.SEPARATE,
		"budget": flt(r.budget_per_occurrence),
		"details": r.details,
	}


def _differs(doc, values):
	for f, v in values.items():
		old = doc.get(f)
		if f in ("start_time", "end_time"):
			old, v = cal.to_time(old), cal.to_time(v)
		elif f in ("budget", "all_day"):
			old, v = flt(old), flt(v)
		else:
			old, v = old or None, v or None
		if old != v:
			return True
	return False


def _sync_rule(r, g, from_date):
	"""`_sync_dates`, with its changes logged as made by this rule."""
	with calendar_log.through(f"Regular activity: {r.description}"):
		return _sync_dates(r, g, from_date)


def _sync_dates(r, g, from_date):
	"""Make a rule's calendar dates from `from_date` on match the rule.

	Dates the rule still produces are updated in place (so their names and
	status stay); dates it no longer produces are removed; new ones are
	added. Dates someone edited by hand, and Done or Cancelled ones, are
	left alone. A date that would clash with another activity or a worship
	service is skipped and reported."""
	want = set(cal.occurrence_dates(r, g.year, from_date=from_date)) if (r.active and r.on_calendar) else set()
	values = _rule_values(r)
	status = "Confirmed" if g.status == "Approved" else "Proposed"
	out = {"created": 0, "updated": 0, "removed": 0, "kept": 0, "skipped": []}

	def skip(d, e):
		frappe.clear_messages()
		out["skipped"].append({
			"rule": r.description, "department": r.department, "date": str(d),
			"reason": frappe.utils.strip_html(str(e)),
		})

	taken = set()
	existing = frappe.get_all(
		"Church Activity",
		filters={"regular_activity": r.name, "start_date": [">=", from_date]},
		fields=["name", "start_date", "manually_edited", "status"],
		order_by="start_date asc",
	)
	for a in existing:
		d = getdate(a.start_date)
		if a.manually_edited or a.status not in cal.ACTIVE_STATUSES:
			taken.add(d)
			out["kept"] += 1
			continue
		if d not in want or d in taken:
			frappe.delete_doc("Church Activity", a.name, ignore_permissions=True)
			out["removed"] += 1
			continue
		taken.add(d)
		doc = frappe.get_doc("Church Activity", a.name)
		if not _differs(doc, values):
			continue
		doc.update(values)
		doc.flags.from_generator = True
		try:
			doc.save(ignore_permissions=True)
			out["updated"] += 1
		except frappe.ValidationError as e:
			# The changed rule clashes on this date: drop the old date and say so.
			frappe.delete_doc("Church Activity", a.name, ignore_permissions=True)
			out["removed"] += 1
			skip(d, e)

	for d in sorted(want - taken):
		doc = frappe.get_doc({
			"doctype": "Church Activity",
			"gpoa": g.name,
			"regular_activity": r.name,
			"status": status,
			"start_date": d,
			"end_date": d,
			**values,
		})
		doc.flags.from_generator = True
		try:
			doc.insert(ignore_permissions=True)
			out["created"] += 1
		except frappe.ValidationError as e:
			skip(d, e)
	return out


@frappe.whitelist()
def generate_dates(gpoa, regular=None, from_date=None):
	"""Bring the calendar in line with the regular activities (saving a
	rule already does this for that rule). See `_sync_dates`."""
	perms.require_calendar_editor()
	gpoa = _require_gpoa(gpoa)
	g = frappe.db.get_value("GPOA", gpoa, ["name", "year", "status"], as_dict=True)
	from_date = getdate(from_date) if from_date else _default_from(g)
	filters = {"gpoa": gpoa}
	if regular:
		filters["name"] = regular
	rules = frappe.get_all("GPOA Regular Activity", filters=filters, fields=REGULAR_FIELDS)
	total = {"created": 0, "updated": 0, "removed": 0, "kept": 0, "skipped": []}
	for r in rules:
		res = _sync_rule(r, g, from_date)
		for k in ("created", "updated", "removed", "kept"):
			total[k] += res[k]
		total["skipped"] += res["skipped"]
	return total


# ------------------------------------------------------------------ report


def department_budget(year):
	"""Per department for one GPOA year: the budget of its regular
	activities, the cost of its planned (one-time) events, and its budget
	requests, with the lines behind each total."""
	name = _gpoa_name(year)
	if not name:
		return None
	depts = defaultdict(lambda: {
		"regular": 0.0, "events": 0.0, "requests": 0.0,
		"regular_rows": [], "event_rows": [], "request_rows": [],
	})
	for r in frappe.get_all(
		"GPOA Regular Activity", filters={"gpoa": name, "active": 1}, fields=REGULAR_FIELDS,
		order_by="description asc",
	):
		d = depts[r.department]
		d["regular"] += flt(r.annual_budget)
		d["regular_rows"].append({
			"name": r.name, "title": r.description, "repeat": cal.rule_label(r), "when": cal.rule_when(r),
			"per": flt(r.budget_per_occurrence), "occurrences": r.occurrences or 0,
			"amount": flt(r.annual_budget), "on_calendar": r.on_calendar,
		})
	for a in frappe.get_all(
		"Church Activity",
		filters={"gpoa": name, "status": ["!=", "Cancelled"], "regular_activity": ["is", "not set"]},
		fields=["name", "title", "department", "status", "start_date", "end_date", "budget"],
		order_by="start_date asc",
		limit_page_length=0,
	):
		d = depts[a.department]
		d["events"] += flt(a.budget)
		d["event_rows"].append({
			"name": a.name, "title": a.title, "status": a.status, "start_date": str(a.start_date) if a.start_date else None,
			"end_date": str(a.end_date or a.start_date) if a.start_date else None, "amount": flt(a.budget),
		})
	for b in frappe.get_all(
		"GPOA Budget Request", filters={"gpoa": name, "status": ["not in", NOT_COUNTED]},
		fields=["name", "description", "department", "area", "amount", "status"], order_by="creation asc",
	):
		d = depts[b.department]
		d["requests"] += flt(b.amount)
		d["request_rows"].append({
			"name": b.name, "title": b.description, "area": b.area, "status": b.status, "amount": flt(b.amount),
		})
	rows = []
	for dept, d in depts.items():
		d["department"] = dept
		d["activities"] = d["regular"] + d["events"]
		d["total"] = d["activities"] + d["requests"]
		rows.append(d)
	rows.sort(key=lambda d: (-d["total"], d["department"] or ""))
	return rows


@frappe.whitelist()
def get_budget_report(year):
	"""Budget per department and the total cost of the planned events."""
	perms.require_planning_access()
	year = int(year)
	rows = department_budget(year)
	if rows is None:
		return {"exists": False, "year": year}
	keys = ("regular", "events", "requests", "activities", "total")
	return {
		"exists": True,
		"year": year,
		"gpoa": _gpoa_name(year),
		"rows": rows,
		"totals": {k: sum(r[k] for r in rows) for k in keys},
		"counts": {
			"regular": sum(len(r["regular_rows"]) for r in rows),
			"events": sum(len(r["event_rows"]) for r in rows),
			"requests": sum(len(r["request_rows"]) for r in rows),
		},
	}
