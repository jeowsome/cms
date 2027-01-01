"""Whole-year totals for the Finance Report page. Finance Team / System Manager only.

Years with a printed yearly report show its figures as they were printed.
Complete years kept in the system (2026 on) show the system's, counted the
same way: White Gift included.
"""
import frappe
from frappe.utils import flt, getdate, nowdate

from church_management.api import permissions as perms
from church_management.church_management import finance_report


def _from_system(year):
	d = finance_report.year_data(year)
	gift = flt(d["white_gift_collected"])
	return {
		"year": year, "source": None, "white_gift": gift,
		"collected": flt(gift + sum(m["collections"] for m in d["months"]), 2),
		"spent": flt(sum(m["disbursements"] + m["white_gift_spent"] for m in d["months"]), 2),
	}


@frappe.whitelist()
def get():
	"""Oldest year first."""
	perms.require_finance()
	rows = frappe.get_all("Printed Finance Report", fields=["year", "collected", "white_gift", "spent", "source"])
	printed = {r.year for r in rows}
	rows += [_from_system(y) for y in finance_report.years()
			 if finance_report.BOOKS_YEAR <= y < getdate(nowdate()).year and y not in printed]
	for r in rows:
		r["left"] = flt(r["collected"] - r["spent"], 2)
	return sorted(rows, key=lambda r: r["year"])
