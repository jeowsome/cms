"""The "Church Events <year>" section of the home page (www/index).

Shows the years the church has published from the GPOA page, high-level
details only: title, department, date, time and place. Budgets, notes,
descriptions and transport are never read here.
"""
import frappe
from frappe.utils import add_days, add_months, cint, getdate, nowdate

from church_management.church_management import church_calendar as cal

# Same rule as the public calendar (api/church_calendar.get_calendar).
FILTERS = {"is_public": 1, "status": ["in", ["Proposed", "Confirmed", "Done"]], "pastor_approval": ["!=", "Declined"]}
FIELDS = [
	"name", "title", "department", "status", "start_date", "end_date", "all_day", "start_time", "end_time",
	"venue", "location_details", "regular_activity",
]

# Department dots, the same colours as the calendar (frontend/src/utils/calendar.js).
COLORS = {
	"Pasig General": "#0ea5e9", "Pasig Sunday School": "#f59e0b", "Pasig Young People": "#f43f5e",
	"Pasig ColSPro": "#8b5cf6", "Pasig Juniors": "#84cc16", "Pasig Ladies": "#ec4899", "Pasig Men": "#6366f1",
	"Pasig Music Team": "#d946ef", "Pasig SocMed": "#06b6d4", "Pasig Couples": "#f97316",
	"Cainta General": "#10b981", "Mission": "#facc15",
}
DEFAULT_COLOR = "#14b8a6"


def department_label(department):
	if department == "Pasig General":
		return "Whole church"
	return (department or "").removeprefix("Pasig ")


def _when(a):
	start, end = getdate(a.start_date), getdate(a.end_date or a.start_date)
	st, et = cal.to_time(a.start_time), cal.to_time(a.end_time)
	time = f"{cal.fmt_time(st)}–{cal.fmt_time(et)}" if st and et and not cint(a.all_day) else ""
	until = ""
	if end != start:
		until = f"until {end.strftime('%a, %b %-d')}"
	return {"day": start.day, "weekday": start.strftime("%a"), "until": until, "time": time}


def _event(a):
	return {
		"title": a.title,
		"department": department_label(a.department),
		"color": COLORS.get(a.department, DEFAULT_COLOR),
		"tentative": a.status == "Proposed",
		"place": a.location_details or (a.venue if a.venue != "Church" else ""),
		**_when(a),
	}


WEEK = 7
UPCOMING_MONTHS = 2


def _span(start, end):
	"""Jan 4 – 10, Jan 28 – Feb 3."""
	first = start.strftime("%b %-d")
	return f"{first} – {end.day}" if (start.year, start.month) == (end.year, end.month) else f"{first} – {end.strftime('%b %-d')}"


def _countdown(start, today):
	days = (start - today).days
	if days < 0:
		return "Happening now"
	return {0: "Today", 1: "Tomorrow"}.get(days, f"In {days} days")


def _by_day(rows, today):
	"""Rows in date order → [{day, weekday, date, past, events}]."""
	days = []
	for a in rows:
		if not days or days[-1]["date"] != a.start:
			days.append({
				"date": a.start, "day": a.start.day, "weekday": a.start.strftime("%a"),
				"label": a.start.strftime("%A, %B %-d"), "past": True, "events": [],
			})
		days[-1]["events"].append(a.event)
		days[-1]["past"] = days[-1]["past"] and a.end < today
	return days


def _month(first, rows, today):
	rows = [a for a in rows if a.start.replace(day=1) == first]
	return {
		"name": first.strftime("%B"), "year": first.year, "days": _by_day(rows, today), "count": len(rows),
		"current": first == today.replace(day=1),
	}


def home(today=None):
	"""What the home page shows of the published years: the nearest event, the
	week after it, its whole month and the next two months. Activities without a
	date yet are left out: only signed-in accounts see those, on the calendar.

	The month in focus is the current one while something is still coming up
	in it, else the next month that has events. Activities held every week are
	named once instead of listed on each date."""
	today = getdate(today or nowdate())
	gpoas = frappe.get_all("GPOA", filters={"calendar_published": 1, "year": [">=", today.year]}, pluck="name")
	if not gpoas:
		return None
	rows = frappe.get_all(
		"Church Activity", filters={**FILTERS, "gpoa": ["in", gpoas], "start_date": ["is", "set"]}, fields=FIELDS,
		order_by="start_date asc, start_time asc, title asc", limit_page_length=0,
	)
	used = list({a.regular_activity for a in rows if a.regular_activity})
	rules = frappe.get_all(
		"GPOA Regular Activity", filters={"name": ["in", used]}, order_by="department asc, description asc",
		fields=["name", "description", "department", "frequency", "repeat_every", "repeat_unit", "weekday",
			"weeks_of_month", "start_month", "months"],
	) if used else []
	weekly = {r.name: r for r in rules if cal.rule_step(r) == ("week", 1)}

	dated = []
	for a in rows:
		if a.regular_activity in weekly and weekly[a.regular_activity].description == a.title:
			continue
		a.start, a.end = getdate(a.start_date), getdate(a.end_date or a.start_date)
		a.event = _event(a)
		dated.append(a)

	coming = [a for a in dated if a.start >= today]
	now = [a for a in dated if a.start < today <= a.end]
	this_month = today.replace(day=1)
	if now and not any(a.start.replace(day=1) == this_month for a in coming):
		nearest, now = now, []  # nothing else starts this month: show what is going on
		focus = this_month
	elif coming:
		nearest = [a for a in coming if a.start == coming[0].start]
		focus = coming[0].start.replace(day=1)
	else:
		return None

	out = {
		"year": focus.year,
		"now": [a.event for a in now],
		"weekly": [{"title": r.description, "department": department_label(r.department), "when": cal.rule_when(r)} for r in weekly.values()],
		"next": None, "week": None, "month": None, "upcoming": [],
	}
	out["tentative"] = any(a.event["tentative"] for a in coming)

	# On a day with several events, the special and whole-church ones lead.
	nearest.sort(key=lambda a: (bool(a.regular_activity), a.department != "Pasig General"))
	first = nearest[0]
	out["next"] = {
		**first.event, "month": first.start.strftime("%B"), "weekday": first.start.strftime("%A"),
		"countdown": _countdown(first.start, today), "also": [a.event for a in nearest[1:]],
	}
	base = max(first.start, today)
	after = [a for a in coming if a.start > base]
	week = [a for a in after if a.start <= add_days(base, WEEK)]
	if week:
		out["week"] = {"title": "The week after", "span": _span(add_days(base, 1), add_days(base, WEEK)), "days": _by_day(week, today)}
	elif after:
		then = [a for a in after if a.start == after[0].start]
		out["week"] = {"title": "After that", "span": then[0].start.strftime("%B %-d"), "days": _by_day(then, today)}
	out["month"] = _month(focus, dated, today)
	for n in range(1, UPCOMING_MONTHS + 1):
		m = _month(getdate(add_months(focus, n)), dated, today)
		if m["count"]:
			out["upcoming"].append(m)
	return out


def for_home_section():
	"""The home page must always open, whatever happens here."""
	try:
		return home()
	except Exception:
		frappe.log_error(title="Home page: could not list the church events")
		return None
