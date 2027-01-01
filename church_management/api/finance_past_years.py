"""The Finance Report page for the years before this system. Finance Team / System Manager only."""
import frappe

from church_management.api import permissions as perms
from church_management.church_management import finance_past_years


@frappe.whitelist()
def get(year):
	"""None when the year has no printed report, or is kept in the books."""
	perms.require_finance()
	return finance_past_years.compute(year)
