"""White Gift SPA endpoints: yearly counts (envelopes per birth month, items,
cash tally) and White Gift Projects with their budget pool, adjustments and
comment threads. Finance Team / admins only."""

import json

import frappe
from frappe import _
from frappe.utils import cint, escape_html, flt, getdate, nowdate

from church_management.api import permissions as perms
from church_management.church_management import year_opening
from church_management import white_gift as wg

WG_FIELDS = ("collection_date", "remarks")
WG_TABLES = {
	"white_gift_entry": ("White Gift Entry", ("month", "amount", "mode")),
	"other_items": ("White Gift Item", ("item", "quantity", "unit", "estimated_value", "month", "remarks")),
	"collection_tally": ("Collection Tally", ("denum_name", "denomination", "quantity", "quantity_coins")),
}
PROJECT_EDITABLE = ("project_name", "progress", "assigned_to_type", "department", "worker", "target_date", "description")


def _payload(value):
	return json.loads(value) if isinstance(value, str) else (value or {})


def _years_with(sql):
	return [int(r[0]) for r in frappe.db.sql(sql) if r[0]]


# ---------------------------------------------------------------------------
# White Gift counts
# ---------------------------------------------------------------------------

@frappe.whitelist()
def get_list(year=None):
	perms.require_finance()
	this_year = getdate(nowdate()).year
	years = sorted(set(_years_with("select distinct collection_year from `tabWhite Gift`")) | {this_year})
	year = cint(year) or this_year
	rows = frappe.get_all(
		"White Gift",
		filters={"collection_year": year},
		fields=["name", "collection_date", "docstatus", "total", "total_cash", "total_cashless",
				"envelope_count", "items_value", "tally_total", "difference", "remarks", "journal_entry"],
		order_by="collection_date desc, name desc",
	)
	# Submitted and draft counts, kept apart (docstatus) so drafts can be shown
	# without being mistaken for the submitted total.
	by_month = frappe.db.sql(
		"""select e.month, e.mode, w.docstatus, sum(e.amount) amount, count(*) entries
		from `tabWhite Gift Entry` e join `tabWhite Gift` w on w.name = e.parent and e.parenttype = 'White Gift'
		where w.docstatus < 2 and w.collection_year = %s group by e.month, e.mode, w.docstatus""",
		year, as_dict=True,
	)
	return {
		"year": year,
		"years": years,
		"rows": rows,
		"by_month": by_month,
		"collected": wg.collected(year),
		"pending": wg.pending_drafts(year),
	}


@frappe.whitelist()
def get_detail(name):
	perms.require_finance()
	doc = frappe.get_doc("White Gift", name)
	out = doc.as_dict()
	out["cancel_reason"] = frappe.db.get_value(
		"Comment", {"reference_doctype": "White Gift", "reference_name": name, "comment_type": "Info"},
		"content", order_by="creation desc",
	) if doc.docstatus == 2 else None
	out["amended_by"] = frappe.db.get_value("White Gift", {"amended_from": name}, "name")
	return out


@frappe.whitelist()
def get_new_defaults():
	perms.require_finance()
	return {
		"denominations": frappe.get_all(
			"Denomination", fields=["name", "denomination", "denum_name"],
			order_by="denomination desc", limit_page_length=0,
		),
	}


def _apply(doc, payload):
	for field in WG_FIELDS:
		if field in payload:
			doc.set(field, payload.get(field))
	for table, (child_doctype, fields) in WG_TABLES.items():
		if table not in payload:
			continue
		doc.set(table, [])
		for row in payload.get(table) or []:
			values = {f: row.get(f) for f in fields if f in row}
			if table == "white_gift_entry" and not flt(values.get("amount")):
				continue  # blank entry rows are just the next empty line
			if table == "other_items" and not (values.get("item") or "").strip():
				continue
			doc.append(table, {"doctype": child_doctype, **values})


@frappe.whitelist()
def save(doc):
	"""Create or update a draft count. Totals are recomputed on the server."""
	perms.require_finance()
	payload = _payload(doc)
	if payload.get("name"):
		existing = frappe.get_doc("White Gift", payload["name"])
		if existing.docstatus != 0:
			frappe.throw(_("Only drafts can be edited."))
		_apply(existing, payload)
		existing.save()
		return existing.as_dict()
	new = frappe.new_doc("White Gift")
	_apply(new, payload)
	new.insert()
	return new.as_dict()


@frappe.whitelist()
def submit(name):
	"""Submit a draft — this posts the Journal Entry to the White Gift accounts."""
	perms.require_finance()
	doc = frappe.get_doc("White Gift", name)
	if doc.docstatus != 0:
		frappe.throw(_("Only drafts can be submitted."))
	doc.submit()
	return doc.as_dict()


@frappe.whitelist()
def delete(name):
	perms.require_finance()
	if frappe.db.get_value("White Gift", name, "docstatus") != 0:
		frappe.throw(_("Only drafts can be deleted."))
	frappe.delete_doc("White Gift", name)
	return {"ok": True}


@frappe.whitelist()
def cancel_and_amend(name, reason):
	"""Cancel a submitted count (its Journal Entry is cancelled too) and open
	an editable copy. The reason is kept on the cancelled record."""
	perms.require_finance()
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Please give a reason for the correction."))
	doc = frappe.get_doc("White Gift", name)
	if doc.docstatus != 1:
		frappe.throw(_("Only submitted counts can be corrected."))
	doc.cancel()
	doc.add_comment("Info", _("Cancelled for correction: {0}").format(escape_html(reason)))
	copy = frappe.copy_doc(doc, ignore_no_copy=False)  # drops the old journal_entry link
	copy.amended_from = doc.name
	copy.docstatus = 0
	copy.insert()
	return {"name": copy.name}


# ---------------------------------------------------------------------------
# White Gift Projects and budget pool
# ---------------------------------------------------------------------------

def _project_years():
	this_year = getdate(nowdate()).year
	years = set(_years_with("select distinct budget_year from `tabWhite Gift Project`"))
	years |= set(_years_with("select distinct budget_year from `tabWhite Gift Budget`"))
	years |= {y + 1 for y in _years_with("select distinct collection_year from `tabWhite Gift` where docstatus = 1")}
	years |= {this_year, this_year + 1}
	return sorted(y for y in years if y >= 2000)


@frappe.whitelist()
def get_overview(budget_year=None):
	perms.require_finance()
	budget_year = cint(budget_year) or getdate(nowdate()).year + 1
	budget_name = frappe.db.get_value("White Gift Budget", {"budget_year": budget_year})
	history = []
	notes = ""
	if budget_name:
		b = frappe.get_doc("White Gift Budget", budget_name)
		notes = b.notes or ""
		history = [r.as_dict() for r in reversed(b.balance_adjustments)]
	projects = frappe.get_all(
		"White Gift Project",
		filters={"budget_year": budget_year},
		fields=["name", "project_name", "status", "progress", "assigned_to_type", "assigned_to",
				"budget_allotted", "initial_budget", "target_date", "modified"],
		order_by="creation asc",
	)
	counts = dict(frappe.db.sql(
		"""select reference_name, count(*) from `tabComment`
		where reference_doctype = 'White Gift Project' and comment_type = 'Comment'
		and reference_name in %(n)s group by reference_name""",
		{"n": [p.name for p in projects] or [""]},
	))
	for p in projects:
		p["comment_count"] = counts.get(p.name, 0)
	return {
		"budget_year": budget_year,
		"years": _project_years(),
		"position": wg.position(budget_year),
		"books_balance": wg.books_balance(),
		"opening_history": history,
		"notes": notes,
		"projects": projects,
	}


@frappe.whitelist()
def get_assignees():
	perms.require_finance()
	return {
		"departments": [d.name for d in frappe.get_all("Department Name", order_by="name asc", limit_page_length=0)],
		"workers": frappe.get_all("Church Worker", filters={"active": 1}, fields=["name", "full_name"],
								  order_by="full_name asc", limit_page_length=0),
	}


def _comments(name):
	return frappe.get_all(
		"Comment",
		filters={"reference_doctype": "White Gift Project", "reference_name": name,
				 "comment_type": ["in", ["Comment", "Info"]]},
		fields=["name", "comment_type", "content", "comment_email", "comment_by", "owner", "creation"],
		order_by="creation asc",
		limit_page_length=0,
	)


@frappe.whitelist()
def get_project(name):
	perms.require_finance()
	doc = frappe.get_doc("White Gift Project", name)
	out = doc.as_dict()
	out["budget_adjustments"] = [r.as_dict() for r in reversed(doc.budget_adjustments)]
	out["comments"] = _comments(name)
	out["position"] = wg.position(doc.budget_year)
	return out


@frappe.whitelist()
def save_project(doc):
	"""Create a project, or update its details and progress. The budget of an
	existing project only changes through adjust_budget."""
	perms.require_finance()
	payload = _payload(doc)
	if payload.get("name"):
		project = frappe.get_doc("White Gift Project", payload["name"])
		old_progress = cint(project.progress)
		old_status = project.status
		for f in PROJECT_EDITABLE:
			if f in payload:
				project.set(f, payload.get(f))
		project.clear_unused_assignee()
		project.save()
		if cint(project.progress) != old_progress:
			msg = _("Progress {0}% → {1}%").format(old_progress, cint(project.progress))
			if project.status != old_status:
				msg += " · " + _("status {0}").format(project.status)
			project.add_comment("Info", msg)
		return get_project(project.name)

	project = frappe.new_doc("White Gift Project")
	for f in PROJECT_EDITABLE + ("budget_year", "budget_allotted"):
		if f in payload:
			project.set(f, payload.get(f))
	project.clear_unused_assignee()
	project.insert()
	project.add_comment("Info", _("Project created with a budget of {0}").format(
		frappe.format_value(project.budget_allotted, {"fieldtype": "Currency"})))
	return get_project(project.name)


@frappe.whitelist()
def adjust_budget(name, new_amount, reason):
	perms.require_finance()
	project = frappe.get_doc("White Gift Project", name)
	new_amount = flt(new_amount)
	if new_amount < 0:
		frappe.throw(_("Budget cannot be negative."))
	if new_amount == flt(project.budget_allotted):
		frappe.throw(_("The new budget is the same as the current one."))
	row = wg.adjustment_row(project.budget_allotted, new_amount, reason)
	project.append("budget_adjustments", row)
	project.budget_allotted = new_amount
	project.flags.via_adjustment = True
	project.save()
	fmt = lambda v: frappe.format_value(v, {"fieldtype": "Currency"})
	project.add_comment("Info", _("Budget adjusted {0} → {1}: {2}").format(
		fmt(row["previous_amount"]), fmt(row["new_amount"]), escape_html(row["reason"])))
	return get_project(name)


@frappe.whitelist()
def set_opening_balance(budget_year, amount, reason):
	"""Set the hand-counted previous balance of a budget year (audited)."""
	perms.require_finance()
	budget_year = cint(budget_year)
	if year_opening.confirmed(budget_year):
		frappe.throw(_("The {0} balance is declared in the Year Opening. Change it there.").format(budget_year))
	amount = flt(amount)
	name = frappe.db.get_value("White Gift Budget", {"budget_year": budget_year})
	doc = frappe.get_doc("White Gift Budget", name) if name else frappe.new_doc("White Gift Budget")
	doc.budget_year = budget_year
	if amount == flt(doc.opening_balance):
		frappe.throw(_("The previous balance is already {0}.").format(
			frappe.format_value(amount, {"fieldtype": "Currency"})))
	doc.append("balance_adjustments", wg.adjustment_row(doc.opening_balance, amount, reason))
	doc.opening_balance = amount
	doc.flags.via_adjustment = True
	doc.save()
	return get_overview(budget_year)


@frappe.whitelist()
def delete_project(name):
	perms.require_finance()
	frappe.delete_doc("White Gift Project", name)
	return {"ok": True}


@frappe.whitelist()
def add_comment(name, content):
	perms.require_finance()
	content = (content or "").strip()
	if not content:
		frappe.throw(_("Write a comment first."))
	frappe.get_doc("White Gift Project", name)  # exists
	frappe.get_doc({
		"doctype": "Comment",
		"comment_type": "Comment",
		"reference_doctype": "White Gift Project",
		"reference_name": name,
		"content": escape_html(content),
		"comment_email": frappe.session.user,
		"comment_by": frappe.utils.get_fullname(frappe.session.user),
	}).insert(ignore_permissions=True)
	return _comments(name)


@frappe.whitelist()
def delete_comment(comment):
	perms.require_finance()
	c = frappe.get_doc("Comment", comment)
	if c.reference_doctype != "White Gift Project" or c.comment_type != "Comment":
		frappe.throw(_("Only project comments can be deleted here."))
	if c.owner != frappe.session.user and not perms.is_admin():
		frappe.throw(_("You can only delete your own comments."))
	name = c.reference_name
	c.delete(ignore_permissions=True)
	return _comments(name)
