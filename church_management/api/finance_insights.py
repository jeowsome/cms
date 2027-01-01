"""Insights of the Finance Report page. Finance Team / System Manager only."""
import frappe

from church_management.api import permissions as perms
from church_management.church_management import finance_insights


@frappe.whitelist()
def get(year=None):
	"""year: the latest one with a finished month when left out."""
	perms.require_finance()
	return finance_insights.compute(year)
