"""White Gift budget arithmetic.

The White Gift collected in year Y pays for the White Gift Projects of year
Y + 1 (the "budget year"). For a budget year:

    available = collected the year before
              + carried over (what was left of the previous budget year)
              + previous balance counted by hand (White Gift Budget, optional)
    remaining = available − budget allotted to that year's projects

The chain of carried-over balances starts at the first budget year that has a
White Gift Budget record or a project, so years before the system was used
never count. Lowering a finished project's budget to what it really cost
returns the rest to the pool, and the leftover carries into the next year.

A confirmed Year Opening replaces both carried-over amounts: what it declares
as left from earlier White Gifts is what the year starts with.
"""

import frappe
from frappe import _
from frappe.utils import flt, now_datetime

from church_management.church_management import year_opening


def collected(year):
	"""Total of the submitted White Gift counts of a calendar year."""
	return flt(frappe.db.sql(
		"select coalesce(sum(total), 0) from `tabWhite Gift` where docstatus = 1 and collection_year = %s",
		year,
	)[0][0])


def pending_drafts(year):
	"""Draft (not yet submitted) White Gift counts of a year: count and total."""
	count, total = frappe.db.sql(
		"select count(*), coalesce(sum(total), 0) from `tabWhite Gift` where docstatus = 0 and collection_year = %s",
		year,
	)[0]
	return {"count": int(count), "total": flt(total)}


def allotted(budget_year):
	return flt(frappe.db.sql(
		"select coalesce(sum(budget_allotted), 0) from `tabWhite Gift Project` where budget_year = %s",
		budget_year,
	)[0][0])


def opening_balance(budget_year):
	return flt(frappe.db.get_value("White Gift Budget", {"budget_year": budget_year}, "opening_balance"))


def first_budget_year():
	years = [
		frappe.db.sql("select min(budget_year) from `tabWhite Gift Budget`")[0][0],
		frappe.db.sql("select min(budget_year) from `tabWhite Gift Project`")[0][0],
	]
	years = [int(y) for y in years if y]
	return min(years) if years else None


def position(budget_year):
	"""The money picture of one budget year (see module docstring)."""
	budget_year = int(budget_year)
	start = first_budget_year()
	start = min(start, budget_year) if start else budget_year

	carried = 0.0
	for year in range(start, budget_year + 1):
		row = {
			"budget_year": year,
			"collection_year": year - 1,
			"collected": collected(year - 1),
			"carried_over": carried,
			"opening_balance": opening_balance(year),
			"allotted": allotted(year),
			"from_year_opening": False,
		}
		declared = year_opening.confirmed(year)
		if declared:
			row.update({"carried_over": 0.0, "from_year_opening": True,
						"opening_balance": flt((declared.funds.get("White Gift") or {}).get("amount"))})
		row["available"] = row["collected"] + row["carried_over"] + row["opening_balance"]
		row["remaining"] = row["available"] - row["allotted"]
		carried = row["remaining"]
	row["pending_drafts"] = pending_drafts(budget_year - 1)
	row["first_budget_year"] = start
	return row


def books_balance():
	"""Current balance of the White Gift cash + cashless accounts in the ledger."""
	settings = frappe.get_single("Church Management Settings")
	accounts = [a for a in (settings.white_gift_cash_account, settings.white_gift_cashless_account) if a]
	if not accounts:
		return None
	return flt(frappe.db.sql(
		"select coalesce(sum(debit - credit), 0) from `tabGL Entry` where is_cancelled = 0 and account in %(a)s",
		{"a": accounts},
	)[0][0])


def adjustment_row(previous, new, reason):
	"""Values of one White Gift Budget Adjustment audit row."""
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Please give a reason for the adjustment."))
	return {
		"adjusted_on": now_datetime(),
		"adjusted_by": frappe.session.user,
		"previous_amount": flt(previous),
		"new_amount": flt(new),
		"change": flt(new) - flt(previous),
		"reason": reason,
	}


def guard_adjustment_log(doc, table, amount_field):
	"""Keep the audit rows append-only and make every change of `amount_field`
	after creation go through an adjustment (flag set by the API)."""
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	old_rows = {r.name: r for r in before.get(table)}
	new_rows = {r.name: r for r in doc.get(table)}
	for name, old in old_rows.items():
		row = new_rows.get(name)
		if not row:
			frappe.throw(_("Adjustment history cannot be deleted."))
		for f in ("previous_amount", "new_amount", "reason", "adjusted_by"):
			if str(row.get(f) or "") != str(old.get(f) or ""):
				frappe.throw(_("Adjustment history cannot be edited."))
	if flt(before.get(amount_field)) != flt(doc.get(amount_field)) and not doc.flags.via_adjustment:
		frappe.throw(_("Use Adjust to change this amount, so the change and its reason are recorded."))
