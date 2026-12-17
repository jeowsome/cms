import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import make_autoname
from frappe.utils import cint, flt

from church_management.white_gift import guard_adjustment_log


def status_for(progress):
	progress = cint(progress)
	if progress >= 100:
		return "Completed"
	if progress > 0:
		return "In Progress"
	return "Not Started"


class WhiteGiftProject(Document):
	"""A project paid from the previous year's White Gift."""

	def autoname(self):
		self.name = make_autoname(f"WGP-{cint(self.budget_year)}-.###", doc=self)

	def clear_unused_assignee(self):
		"""Drop the link the assignee type doesn't use. The API calls this before
		saving, because Frappe validates links before validate() runs."""
		if self.assigned_to_type != "Department":
			self.department = None
		if self.assigned_to_type != "Worker":
			self.worker = None

	def validate(self):
		self.project_name = (self.project_name or "").strip()
		if not self.project_name:
			frappe.throw(_("Project name is required."))
		if cint(self.budget_year) < 2000:
			frappe.throw(_("Budget year is required."))
		if flt(self.budget_allotted) < 0:
			frappe.throw(_("Budget cannot be negative."))

		self.progress = min(max(flt(self.progress), 0), 100)
		self.status = status_for(self.progress)
		self.clear_unused_assignee()

		if self.assigned_to_type == "Department":
			self.assigned_to = self.department or ""
		elif self.assigned_to_type == "Worker":
			self.assigned_to = (
				frappe.db.get_value("Church Worker", self.worker, "full_name") or self.worker
			) if self.worker else ""
		else:
			self.assigned_to = ""

		if self.is_new():
			self.initial_budget = flt(self.budget_allotted)
			if self.get("budget_adjustments"):
				frappe.throw(_("A new project cannot have adjustment history."))
		else:
			before = self.get_doc_before_save()
			if before and cint(before.budget_year) != cint(self.budget_year):
				frappe.throw(_("The budget year of a project cannot be changed."))
		guard_adjustment_log(self, "budget_adjustments", "budget_allotted")

	def on_trash(self):
		if self.get("budget_adjustments") or cint(self.progress) > 0:
			frappe.throw(_("This project has started or has budget adjustments, so it cannot be deleted. Adjust its budget to zero instead."))
