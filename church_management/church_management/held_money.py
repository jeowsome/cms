"""Money held aside: counted at the year's opening but declared in no fund.

The Year Opening counts the cash on hand and the GCash. What is above the
declared balances belongs to no fund; most likely it is owed to a creditor who
paid for the church before its debts were recorded. This module follows that
money, and the box it sits in, from January 1 of the opening on:

  held         counted − declared, then every movement since:
               + / −  entries made by hand (found money, other payments)
               −      reimbursements of debts recorded after the opening
                      ("late" debts: the opening did not set money aside)
               −      items of earlier years handed out after the count: their
                      money was in the count but not in the declared balance
  box          everything counted: the declared part (moved by collections and
               claims) plus what is held — what a new count should find

The cash box is the General fund's cash; the other funds' cash is kept apart.
GCash holds the cashless money of every fund.
"""
import frappe
from frappe.utils import flt, getdate, nowdate

from church_management.church_management import finance as fin
from church_management.church_management import year_opening as yo

CHANNELS = ("Cash", "GCash")
COUNTED = {"Cash": "general_cash_counted", "GCash": "gcash_counted"}
GAP = {"Cash": "cash_discrepancy", "GCash": "gcash_discrepancy"}


def ready():
	return yo.ready() and bool(frappe.db.table_exists("Held Money Entry"))


def opening(channel):
	"""The last confirmed Year Opening in which this box was counted."""
	if not ready():
		return None
	row = frappe.get_all("Year Opening", filters={"status": "Confirmed", COUNTED[channel]: [">", 0]},
		fields=["name", "year", "confirmed_on", f"{COUNTED[channel]} as counted", f"{GAP[channel]} as held"],
		order_by="year desc", limit=1)
	return row[0] if row else None


def _in_box(channel, source):
	"""Whether a source account's money sits in this box."""
	if yo.channel_of(source) == "cashless":
		return channel == "GCash"
	return channel == "Cash" and fin.fund_for_source(source) == "General"


def _reimbursements(start):
	return frappe.db.sql("""
		select r.name, r.posting_date, r.creditor, r.source_account, ifnull(r.from_held, '') as from_held, r.received_by,
			r.reference, sum(a.amount) as amount, sum(if(p.posting_date < %(start)s, a.amount, 0)) as old
		from `tabCreditor Reimbursement` r
		join `tabCreditor Reimbursement Allocation` a on a.parent = r.name
		join `tabCreditor Payable` p on p.name = a.payable
		where r.docstatus = 1 and r.posting_date >= %(start)s
		group by r.name order by r.posting_date, r.name""", {"start": start}, as_dict=True)


def _claimed_since(lines, o):
	"""Church-paid lines of earlier years whose last claim came after the count."""
	rows = [ln for ln in lines if ln.kind == "line" and ln.cash_out and ln.year < o.year]
	if not rows:
		return []
	claims = dict(frappe.db.sql(
		"""select row_name, max(timestamp) from `tabDisbursement Audit Log`
		where action = 'Claim' and row_name in %s group by row_name""", (tuple(ln.row_name for ln in rows),)))
	return [(claims[ln.row_name], ln) for ln in rows if claims.get(ln.row_name) and claims[ln.row_name] > o.confirmed_on]


def position(channel):
	"""One box: what was counted, every movement of the held part, and month
	by month what a count should find. None until an opening counted it."""
	from church_management.church_management.fund_summary import BOOKS_START, lines_in_range

	o = opening(channel)
	if not o:
		return None
	start, today = f"{o.year}-01-01", getdate(nowdate())
	lines = lines_in_range(BOOKS_START, f"{max(today.year, o.year)}-12-31")
	reimbursements = _reimbursements(start)

	moves = []
	for e in frappe.get_all("Held Money Entry", filters={"channel": channel, "docstatus": 1, "posting_date": [">=", start]},
			fields=["name", "posting_date", "direction", "amount", "description", "received_by", "reference"]):
		moves.append({"date": getdate(e.posting_date), "what": e.description, "who": e.received_by, "reference": e.reference,
					  "amount": flt(e.amount) if e.direction == "In" else -flt(e.amount), "document": e.name, "kind": "entry"})
	for r in reimbursements:
		if r.from_held == channel:
			moves.append({"date": r.posting_date, "what": f"Repaid {r.creditor}", "who": r.received_by, "reference": r.reference,
						  "amount": -flt(r.amount), "document": r.name, "kind": "reimbursement"})
		elif not r.from_held and flt(r.old) and _in_box(channel, r.source_account):
			moves.append({"date": r.posting_date, "what": f"Repaid {r.creditor} for before {o.year}", "who": r.received_by,
						  "reference": r.reference, "amount": -flt(r.old), "document": r.name, "kind": "reimbursement"})
	for when, ln in _claimed_since(lines, o):
		if _in_box(channel, ln.source):
			moves.append({"date": getdate(when), "what": f"{fin.line_label({**ln, 'worker': ln.payee}) or ln.purpose}, claimed from {ln.month} {ln.year}",
						  "who": ln.received_by, "reference": None, "amount": -ln.amount, "document": ln.disbursement, "kind": "claim"})
	moves.sort(key=lambda m: (m["date"], m["document"]))
	held = flt(o.held)
	for m in moves:
		held = flt(held + m["amount"], 2)
		m["balance"] = held

	# The declared part moves with collections and claims
	accounts = [a for _l, accs, _c, ch, fund in fin.fund_ledgers() for a in accs
				if (ch == "cashless" if channel == "GCash" else ch == "cash" and fund == "General")]
	months = {}

	def month(y, m):
		return months.setdefault((int(y), int(m)), {"collected": 0.0, "paid": 0.0, "held": 0.0})

	if accounts:
		for y, m, amt in frappe.db.sql(
			"""select year(posting_date), month(posting_date), sum(debit) - sum(credit) from `tabGL Entry`
			where is_cancelled = 0 and account in %s and posting_date >= %s group by 1, 2""", (tuple(accounts), start)):
			month(y, m)["collected"] += flt(amt)
	for ln in lines:
		if ln.cash_out and ln.year >= o.year and _in_box(channel, ln.source):
			month(ln.year, ln.m_idx)["paid"] += ln.amount
	for r in reimbursements:
		if not r.from_held and _in_box(channel, r.source_account) and flt(r.amount) - flt(r.old):
			month(r.posting_date.year, r.posting_date.month)["paid"] += flt(r.amount) - flt(r.old)
	for m in moves:
		month(m["date"].year, m["date"].month)["held"] += m["amount"]
	box, by_month = flt(o.counted), []
	for (y, m), v in sorted(months.items()):
		box = flt(box + v["collected"] - v["paid"] + v["held"], 2)
		by_month.append({"label": f"{fin.MONTH_NAMES[m - 1]} {y}", **{k: flt(a, 2) for k, a in v.items()}, "expected": box})
	return {
		"channel": channel, "year": o.year, "counted": flt(o.counted), "held_at_start": flt(o.held),
		"declared_at_start": flt(flt(o.counted) - flt(o.held), 2), "held": held, "expected": box,
		"moves": [{**m, "date": str(m["date"])} for m in moves], "months": by_month,
	}


def held_balance(channel):
	p = position(channel)
	return p["held"] if p else None
