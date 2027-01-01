"""Year Opening endpoints for the SPA. Finance Team / System Manager only."""
import frappe
from frappe import _
from frappe.utils import cint, flt, get_fullname, getdate, now_datetime, nowdate

from church_management.api import permissions as perms
from church_management.church_management import disbursement_audit as audit
from church_management.church_management import finance as fin
from church_management.church_management import year_opening as yo

FIRST_YEAR = 2027  # the books start in 2026: the first year with something to carry over


def _doc(year, for_update=False):
	name = frappe.db.get_value("Year Opening", {"year": cint(year)})
	return frappe.get_doc("Year Opening", name, for_update=for_update) if name else None


def _check_year(year):
	year = cint(year)
	if not FIRST_YEAR <= year <= getdate(nowdate()).year:
		frappe.throw(_("A Year Opening can be made from {0} up to the current year.").format(FIRST_YEAR))
	return year


@frappe.whitelist()
def get(year=None):
	perms.require_finance()
	this_year = getdate(nowdate()).year
	year = _check_year(year or this_year)
	doc = _doc(year)
	books = yo.books(year)
	saved = {r.fund: r for r in doc.funds} if doc else {}
	rows = []
	for f in fin.FUNDS:
		b, r = books[f], saved.get(f)
		rows.append({
			"fund": f, "books_cash": b["cash"], "books_cashless": b["cashless"], "books": flt(b["cash"] + b["cashless"], 2),
			"cash": flt(r.cash) if r else b["cash"], "cashless": flt(r.cashless) if r else b["cashless"],
			"reason": (r.reason if r else "") or "",
			"books_when_confirmed": flt(r.books_amount) if r and doc.status == "Confirmed" else None,
		})
	return {
		"year": year, "years": list(range(FIRST_YEAR, this_year + 1)),
		"status": doc.status if doc else "New", "funds": rows,
		"white_gift_collected": sum(yo.white_gift_collected(year - 1).values()),
		"general_cash_counted": flt(doc.general_cash_counted) if doc else 0,
		"gcash_counted": flt(doc.gcash_counted) if doc else 0,
		"notes": (doc.notes if doc else "") or "",
		"confirmed_by": get_fullname(doc.confirmed_by) if doc and doc.confirmed_by else None,
		"confirmed_on": str(doc.confirmed_on) if doc and doc.confirmed_on else None,
		"history": frappe.get_all("Disbursement Audit Log",
			filters={"reference_doctype": "Year Opening", "reference_name": doc.name},
			fields=["name", "timestamp", "user_name", "action", "summary", "reason"],
			order_by="timestamp desc, creation desc") if doc else [],
	}


@frappe.whitelist()
def save(year, funds, general_cash_counted=0, gcash_counted=0, notes=None):
	"""Save the draft. Nothing uses it until it is confirmed."""
	perms.require_finance()
	year = _check_year(year)
	doc = _doc(year, for_update=True) or frappe.new_doc("Year Opening")
	if doc.status == "Confirmed":
		frappe.throw(_("The {0} opening is confirmed. Reopen it to change it.").format(year))
	funds = frappe.parse_json(funds) if isinstance(funds, str) else funds
	given = {f.get("fund"): f for f in funds}
	doc.update({"year": year, "status": "Draft", "general_cash_counted": flt(general_cash_counted),
				"gcash_counted": flt(gcash_counted), "notes": (notes or "").strip() or None})
	doc.set("funds", [{
		"fund": f, "cash": flt((given.get(f) or {}).get("cash"), 2), "cashless": flt((given.get(f) or {}).get("cashless"), 2),
		"reason": ((given.get(f) or {}).get("reason") or "").strip() or None,
	} for f in fin.FUNDS])
	_save(doc)
	return get(year)


@frappe.whitelist()
def confirm(year):
	"""Make the saved draft the year's beginning balances."""
	perms.require_finance()
	doc = _doc(_check_year(year), for_update=True)
	if not doc:
		frappe.throw(_("Save the opening first."))
	if doc.status == "Confirmed":
		frappe.throw(_("The {0} opening is already confirmed.").format(doc.year))
	books = yo.books(doc.year)
	lines = []
	for r in doc.funds:
		r.books_amount = flt(sum(books[r.fund].values()), 2)
		diff = flt(flt(r.amount) - r.books_amount, 2)
		# Dropping the centavos needs no explaining
		if abs(diff) >= 1 and len((r.reason or "").strip()) < audit.MIN_REASON:
			frappe.throw(_("{0}: the declared ₱{1:,.2f} differs from the books (₱{2:,.2f}). Give a reason.").format(
				r.fund, r.amount, r.books_amount))
		lines.append(f"{r.fund}: ₱{r.amount:,.2f} (books ₱{r.books_amount:,.2f})" + (f" — {r.reason}" if r.reason else ""))
	doc.update({"status": "Confirmed", "confirmed_by": frappe.session.user, "confirmed_on": now_datetime()})
	_save(doc)
	if doc.cash_discrepancy:
		lines.append(f"Cash discrepancy, in no fund: ₱{doc.cash_discrepancy:,.2f}")
	if doc.gcash_discrepancy:
		lines.append(f"GCash discrepancy, in no fund: ₱{doc.gcash_discrepancy:,.2f}")
	_log(doc, "Opening Confirmed", "\n".join(lines))
	return get(doc.year)


@frappe.whitelist()
def reopen(year, reason):
	perms.require_finance()
	audit.require_reason(reason, _("reopening the year's beginning balances"))
	doc = _doc(_check_year(year), for_update=True)
	if not doc or doc.status != "Confirmed":
		frappe.throw(_("Only a confirmed opening can be reopened."))
	doc.update({"status": "Draft", "confirmed_by": None, "confirmed_on": None})
	_save(doc)
	_log(doc, "Opening Reopened", _("Beginning balances follow the books again until confirmed."), reason)
	return get(doc.year)


def _save(doc):
	doc.flags.via_app = True
	doc.save(ignore_permissions=True)


def _log(doc, action, summary, reason=None):
	frappe.get_doc({
		"doctype": "Disbursement Audit Log", "action": action, "year": doc.year, "line_label": f"Year Opening {doc.year}",
		"amount": sum(flt(r.amount) for r in doc.funds), "summary": summary, "reason": (reason or "").strip() or None,
		"reference_doctype": "Year Opening", "reference_name": doc.name,
	}).insert(ignore_permissions=True)
