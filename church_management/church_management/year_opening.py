"""Year Opening: what each fund starts a year with.

The books propose it (last year's beginning + collections − claimed and
unclaimed lines); finance confirms it or declares another amount with a
reason. From then on the confirmed amounts are the year's beginning balances,
so a later correction of last year no longer moves them: the page only tells
that the books now differ.

White Gift is declared as what was left from the years before. Last year's
White Gift collection, which pays for this year's projects, is added to it
from the books.

Money counted on top of the declared balances (cash on hand, GCash) is kept on
the record as a discrepancy and is part of no fund. No journal entry is
posted: the fund accounts already carry over in the ledger.
"""
import calendar

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from church_management.church_management import finance as fin

CHANNELS = ("cash", "cashless")


def ready():
	"""False on a site that has not been migrated yet."""
	return bool(frappe.db.table_exists("Year Opening") and frappe.db.table_exists("Year Opening Fund"))


def latest(year):
	"""The confirmed opening that `year` runs on — its own, or the last one before it."""
	if not ready():
		return None
	row = frappe.get_all("Year Opening", filters={"status": "Confirmed", "year": ["<=", cint(year)]},
		fields=["name", "year", "confirmed_on"], order_by="year desc", limit=1)
	if not row:
		return None
	funds = frappe.get_all("Year Opening Fund", filters={"parent": row[0].name, "parenttype": "Year Opening"},
		fields=["fund", "cash", "cashless", "amount"])
	return frappe._dict(name=row[0].name, year=cint(row[0].year), confirmed_on=row[0].confirmed_on, funds={f.fund: f for f in funds})


def confirmed(year):
	o = latest(year)
	return o if o and o.year == cint(year) else None


def _gl(accounts, from_date, to_date):
	if not accounts:
		return 0.0
	return flt(frappe.db.sql(
		"""select coalesce(sum(debit) - sum(credit), 0) from `tabGL Entry`
		where is_cancelled = 0 and account in %s and posting_date between %s and %s""",
		(tuple(accounts), from_date, to_date))[0][0])


def channel_of(source):
	return "cashless" if "cashless" in (source or "").lower() else "cash"


def white_gift_collected(year):
	"""The White Gift of a year as posted in the books, by channel."""
	out = dict.fromkeys(CHANNELS, 0.0)
	for _label, accounts, _cum, channel, fund in fin.fund_ledgers():
		if fund == "White Gift":
			out[channel] += _gl(accounts, f"{year}-01-01", f"{year}-12-31")
	return out


def books(year):
	"""What the books say each fund starts `year` with, by channel:
	{fund: {cash, cashless}}. White Gift without last year's collection."""
	from church_management.church_management.fund_summary import BOOKS_START, LONG_AGO, committed, is_before, lines_in_range

	year = cint(year)
	prev = latest(year - 1)
	since = f"{prev.year}-01-01" if prev else LONG_AGO
	end = f"{year - 1}-12-31"
	out = {f: dict.fromkeys(CHANNELS, 0.0) for f in fin.FUNDS}
	if prev:
		for f in fin.FUNDS:
			for ch in CHANNELS:
				out[f][ch] += flt((prev.funds.get(f) or {}).get(ch))
		for ch, amt in white_gift_collected(prev.year - 1).items():
			out["White Gift"][ch] += amt
	for _label, accounts, _cum, channel, fund in fin.fund_ledgers():
		out[fund][channel] += _gl(accounts, since, end)
	lines = lines_in_range(BOOKS_START, end)
	gone = committed([ln for ln in lines if not prev or not is_before(ln, getdate(since))], lines, since, end)
	for f in fin.FUNDS:
		for ch in CHANNELS:
			out[f][ch] -= gone[f][ch]
	for ch, amt in white_gift_collected(year - 1).items():
		out["White Gift"][ch] -= amt
	return {f: {ch: flt(v, 2) for ch, v in by.items()} for f, by in out.items()}


def beginning_by_channel(year):
	"""The year's beginning balances — confirmed, or else from the books —
	with last year's White Gift included."""
	o = confirmed(year)
	out = {f: {ch: flt((o.funds.get(f) or {}).get(ch)) for ch in CHANNELS} for f in fin.FUNDS} if o else books(year)
	for ch, amt in white_gift_collected(cint(year) - 1).items():
		out["White Gift"][ch] = flt(out["White Gift"][ch] + amt, 2)
	return out


def late_payables(year=None):
	"""{payable: opening year} for debts dated before the opening in force but
	recorded after it was confirmed. The declared balances know nothing of
	them, so they are no fund's to pay: money held aside pays them."""
	o = latest(year or getdate(nowdate()).year)
	if not o or not fin.schema_ready():
		return {}
	names = frappe.get_all("Creditor Payable", pluck="name",
		filters={"docstatus": 1, "posting_date": ["<", f"{o.year}-01-01"], "creation": [">", o.confirmed_on]})
	return dict.fromkeys(names, o.year)


# ---------------------------------------------------------------- money available

def fund_money(year=None, month=None):
	"""What each fund holds and can still give out, up to the end of this
	month (or of the given month, when that is later). None until an opening
	is confirmed: without one the amounts cannot be trusted to warn anybody.

	Unclaimed lines of earlier years were taken out of the beginning balance
	already: their money is set aside, so it is not part of what the fund
	holds, and claiming them is never "more than the fund has" (None)."""
	from church_management.church_management import fund_summary

	today = getdate(nowdate())
	if year and cint(year) < today.year:
		return None
	y, m = max((today.year, today.month), (cint(year), cint(month)))
	o = latest(y)
	if not o:
		return None
	to = f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"
	fs = fund_summary.compute(f"{y}-01-01", to, with_comments=False)
	return {
		"year": y, "opening_year": o.year, "month": fin.MONTH_NAMES[m - 1],
		"funds": [{
			"fund": f["fund"], "beginning": f["beginning"], "collections": f["collections"],
			"in_fund": flt(f["cash_balance"] - f["pending_before"], 2),  # not handed out yet
			"promised": flt(f["pending"] + f["owed"], 2),
			"left": f["balance"],
		} for f in fs["funds"]],
	}


def over_fund_reason(doc, amount, source, reason):
	"""Warn when a claim hands out more than its fund holds: it goes through
	only with a reason. Returns the text for the audit log, or None."""
	money = fund_money(doc.year_recorded, fin.month_index(doc.month_recorded))
	if not money:
		return None
	fund = fin.fund_for_source(source)
	holds = next(f["in_fund"] for f in money["funds"] if f["fund"] == fund)
	short = flt(flt(amount) - holds, 2)
	if short <= 0:
		return None
	reason = (reason or "").strip()
	if len(reason) < 5:
		frappe.throw(_(
			"The {0} fund holds ₱{1:,.2f}; this claim of ₱{2:,.2f} is ₱{3:,.2f} more. Give a reason to claim it anyway."
		).format(fund, holds, flt(amount), short), title=_("More than the fund holds"))
	return _("₱{0:,.2f} more than the {1} fund held: {2}").format(short, fund, reason)
