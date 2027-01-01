"""Excel download of one year of the church calendar, for planners.

Sheets:
  Events    every activity of the year (cancelled ones too, greyed), with
            date, time, department, Regular / Special event, status, place,
            budget, sponsorship, transport, headcount and notes; activities
            planned for the year without a date yet are at the end
  Summary   events and calendar budget per month and per department
  Holidays  the year's Philippine holidays

Budgets are planner-only, so the download needs GPOA planning access.
"""
import io
from collections import defaultdict
from datetime import date

import frappe
from frappe.utils import flt, getdate, now_datetime
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from church_management.api import permissions as perms
from church_management.church_management import church_calendar as cal

MONEY = "#,##0.00"
DATE = "ddd, mmm d, yyyy"
HEAD_FILL = PatternFill("solid", fgColor="1E3A5F")
HEAD_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=14)
MUTED = Font(italic=True, color="7F7F7F")
BOLD = Font(bold=True)
TOTAL_FILL = PatternFill("solid", fgColor="E8EEF5")
SPECIAL_FILL = PatternFill("solid", fgColor="FFF7E6")
CANCELLED_FILL = PatternFill("solid", fgColor="E7E6E6")
HOLIDAY_FONT = Font(bold=True, color="C00000")

FIELDS = [
	"name", "title", "department", "status", "start_date", "end_date", "all_day", "start_time", "end_time",
	"venue", "location_details", "service_relation", "regular_activity", "budget", "sponsored", "sponsored_by",
	"pledged_amount", "transport_needed", "headcount", "notes", "details",
]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
	"November", "December"]


@frappe.whitelist()
def export_calendar(year):
	perms.require_planning_access()
	year = int(year)
	content = build_workbook(year)
	frappe.response["filename"] = f"JBC_Calendar_{year}.xlsx"
	frappe.response["filecontent"] = content
	frappe.response["type"] = "binary"


def _time(a):
	if not a.start_date:
		return ""
	if a.all_day:
		return "All day"
	st, et = cal.to_time(a.start_time), cal.to_time(a.end_time)
	if not (st and et):
		return "Time not set"
	return f"{cal.fmt_time(st)}–{cal.fmt_time(et)}"


def _header(ws, row, labels, widths):
	for i, (label, width) in enumerate(zip(labels, widths), start=1):
		c = ws.cell(row=row, column=i, value=label)
		c.fill, c.font = HEAD_FILL, HEAD_FONT
		c.alignment = Alignment(vertical="center", wrap_text=True)
		ws.column_dimensions[get_column_letter(i)].width = width


def _title(ws, text, sub):
	ws["A1"] = text
	ws["A1"].font = TITLE_FONT
	ws["A2"] = sub
	ws["A2"].font = MUTED


def build_workbook(year):
	rows = frappe.get_all(
		"Church Activity",
		filters={"start_date": ["<=", f"{year}-12-31"], "end_date": [">=", f"{year}-01-01"]},
		fields=FIELDS,
		order_by="start_date asc, start_time asc, department asc, title asc",
		limit_page_length=0,
	)
	gpoa = frappe.db.get_value("GPOA", {"year": year}, "name")
	if gpoa:
		rows += cal.undated({"gpoa": gpoa}, FIELDS)
	from church_management.api.church_calendar import _holidays

	holidays = _holidays(date(year, 1, 1), date(year, 12, 31))
	holiday_on = {h["date"]: h["name"] for h in holidays}
	stamp = f"Downloaded {now_datetime().strftime('%b %-d, %Y %-I:%M %p')}. Budgets are planner-only."

	wb = Workbook()

	# ---- Events
	ws = wb.active
	ws.title = "Events"
	_title(ws, f"JBC Pasig church calendar {year}", stamp)
	labels = ["Date", "End date", "Time", "Department", "Event", "Type", "Status", "Holiday", "Venue / place",
		"Worship service", "Budget", "Sponsored by", "Pledged", "Transport", "Headcount", "Notes"]
	widths = [18, 18, 18, 22, 34, 14, 11, 22, 24, 28, 12, 20, 12, 10, 10, 50]
	_header(ws, 4, labels, widths)
	r = 5
	for a in rows:
		# getdate(None) is today, so a missing date must not reach it.
		sd = getdate(a.start_date) if a.start_date else "No date yet"
		ed = getdate(a.end_date) if a.end_date else sd
		regular = bool(a.regular_activity)
		place = " · ".join(x for x in (a.venue, a.location_details) if x)
		notes = " ".join(x.strip() for x in (a.notes, a.details) if x and x.strip())
		values = [
			sd, ed if ed != sd else None, _time(a), a.department, a.title, "Regular" if regular else "Special event",
			a.status, holiday_on.get(str(sd), ""), place,
			"" if (a.service_relation or cal.SEPARATE) == cal.SEPARATE else a.service_relation,
			"Sponsored" if a.sponsored else flt(a.budget) or None, a.sponsored_by if a.sponsored else "",
			flt(a.pledged_amount) or None if a.sponsored else None, "Yes" if a.transport_needed else "",
			a.headcount or None, notes,
		]
		for col, v in enumerate(values, start=1):
			c = ws.cell(row=r, column=col, value=v)
			c.alignment = Alignment(vertical="top", wrap_text=col in (5, 9, 16))
			if col in (1, 2):
				c.number_format = DATE
			elif col in (11, 13) and isinstance(v, float):
				c.number_format = MONEY
			if a.status == "Cancelled":
				c.fill = CANCELLED_FILL
				c.font = Font(color="7F7F7F", strike=col == 5)
			elif not regular:
				c.fill = SPECIAL_FILL
		if holiday_on.get(str(sd)):
			ws.cell(row=r, column=8).font = HOLIDAY_FONT
		r += 1
	ws.freeze_panes = "A5"
	ws.auto_filter.ref = f"A4:{get_column_letter(len(labels))}{max(r - 1, 4)}"

	# ---- Summary (calendar budget = budgets of activities not cancelled; sponsored count as 0)
	ws = wb.create_sheet("Summary")
	_title(ws, f"Calendar {year} at a glance", "Cancelled activities are left out. Sponsored activities count as ₱0.")
	live = [a for a in rows if a.status != "Cancelled"]
	_header(ws, 4, ["Month", "Events", "Regular dates", "Special events", "Budget"], [16, 10, 14, 14, 14])
	r = 5
	for m in range(12):
		items = [a for a in live if a.start_date and getdate(a.start_date).year == year and getdate(a.start_date).month == m + 1]
		vals = [MONTHS[m], len(items), sum(1 for a in items if a.regular_activity),
			sum(1 for a in items if not a.regular_activity), sum(flt(a.budget) for a in items)]
		for col, v in enumerate(vals, start=1):
			c = ws.cell(row=r, column=col, value=v)
			if col == 5:
				c.number_format = MONEY
		r += 1
	items = [a for a in live if not a.start_date]
	if items:
		for col, v in enumerate(["No date yet", len(items), 0, len(items), sum(flt(a.budget) for a in items)], start=1):
			c = ws.cell(row=r, column=col, value=v)
			if col == 5:
				c.number_format = MONEY
		r += 1
	_total_row(ws, r, 5, ["Total", f"=SUM(B5:B{r - 1})", f"=SUM(C5:C{r - 1})", f"=SUM(D5:D{r - 1})", f"=SUM(E5:E{r - 1})"])

	r += 3
	ws.cell(row=r - 1, column=1, value="By department").font = BOLD
	_header(ws, r, ["Department", "Events", "Regular dates", "Special events", "Budget"], [16, 10, 14, 14, 14])
	ws.column_dimensions["A"].width = 26
	by_dept = defaultdict(list)
	for a in live:
		by_dept[a.department].append(a)
	first = r + 1
	for dept in sorted(by_dept):
		r += 1
		items = by_dept[dept]
		vals = [dept, len(items), sum(1 for a in items if a.regular_activity),
			sum(1 for a in items if not a.regular_activity), sum(flt(a.budget) for a in items)]
		for col, v in enumerate(vals, start=1):
			c = ws.cell(row=r, column=col, value=v)
			if col == 5:
				c.number_format = MONEY
	r += 1
	_total_row(ws, r, 5, ["Total", f"=SUM(B{first}:B{r - 1})", f"=SUM(C{first}:C{r - 1})", f"=SUM(D{first}:D{r - 1})",
		f"=SUM(E{first}:E{r - 1})"])

	# ---- Holidays
	ws = wb.create_sheet("Holidays")
	_title(ws, f"Philippine holidays {year}", "Dates marked (estimated) are set by proclamation later in the year.")
	_header(ws, 4, ["Date", "Holiday"], [20, 44])
	for i, h in enumerate(holidays, start=5):
		ws.cell(row=i, column=1, value=getdate(h["date"])).number_format = DATE
		ws.cell(row=i, column=2, value=h["name"])

	for sheet in wb.worksheets:
		sheet.page_setup.orientation = "landscape"
		sheet.page_setup.fitToWidth = 1
		sheet.page_setup.fitToHeight = 0
		sheet.sheet_properties.pageSetUpPr.fitToPage = True

	buf = io.BytesIO()
	wb.save(buf)
	return buf.getvalue()


def _total_row(ws, row, ncols, values):
	for col, v in enumerate(values, start=1):
		c = ws.cell(row=row, column=col, value=v)
		c.font, c.fill = BOLD, TOTAL_FILL
		if col == ncols:
			c.number_format = MONEY
