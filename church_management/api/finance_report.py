"""Finance Report page. Finance Team / System Manager only."""
import frappe

from church_management.api import permissions as perms
from church_management.church_management import finance_report


@frappe.whitelist()
def get(years=None):
	"""years: JSON list; the last two complete years when left out."""
	perms.require_finance()
	return finance_report.compute(frappe.parse_json(years) if years else None)
