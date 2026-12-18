"""GPOA Regular Activity: "Twice a Month" became "Monthly" on two picked
weeks (the repeat options were renamed). Rows with no weeks picked ran on
the 1st and 3rd week, so they keep those."""
import frappe


def execute():
	for r in frappe.get_all(
		"GPOA Regular Activity", filters={"frequency": "Twice a Month"}, fields=["name", "weeks_of_month"]
	):
		weeks = r.weeks_of_month or ""
		if len([w for w in weeks.split(",") if w.strip()]) < 2:
			weeks = "1,3"
		frappe.db.set_value(
			"GPOA Regular Activity", r.name, {"frequency": "Monthly", "weeks_of_month": weeks}, update_modified=False
		)
