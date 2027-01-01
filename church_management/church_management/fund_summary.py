"""Fund Summary: how much money each fund has, for any range of months.

Replaces the pivot tables the finance team built by hand (Sheet1/Sheet2):

  beginning       what each fund had left when the range starts: everything
                  collected before it − everything committed before it. The
                  year's carry-over, when the range starts on January 1
  collections     active GL postings on each fund's cash and cashless
                  accounts in the range, cash and cashless combined
  disbursements   committed basis — Claimed + Unclaimed, Voided excluded —
                  for every monthly document whose month lies in the range,
                  plus direct creditor payables dated in the range
  balance         beginning + collections − disbursements, per fund and in
                  total: what is left to spend

Every fund follows the same rule, so the balance at the end of one year is
the beginning balance of the next — unless finance confirmed a Year Opening,
which then is what the year starts with (see year_opening). Disbursements are recorded since January
2026 (BOOKS_START); older documents are stale history and never count.

White Gift collected at the end of a year pays for the next year's projects,
so its beginning balance is also split into last year's collection and what
was left from the years before.

Every figure of a fund is also split into cash and cashless (by_channel), by
the account the money came into or the line is charged to. Money moved from
one to the other (GCash taken out as cash) is not recorded anywhere, so one
side can fall below zero while the fund itself is right.

Each fund also shows where its balance sits: church money actually paid out
(claimed lines paid by the church + reimbursements to creditors), what is
still pending, and what is owed to creditors. Cash − pending (of the range and
from before it) − owed equals the balance.
"""
import frappe
from frappe.utils import add_days, flt, getdate

from church_management.church_management import creditors as cred
from church_management.church_management import finance as fin
from church_management.church_management import year_opening as yo


BOOKS_START = "2026-01-01"  # the first month whose disbursements are complete
LONG_AGO = "1900-01-01"


def collections_by_channel(from_date, to_date, settings=None):
	"""{fund: {cash, cashless}}"""
	out = {f: dict.fromkeys(yo.CHANNELS, 0.0) for f in fin.FUNDS}
	for _label, accounts, _cumulative, channel, fund in fin.fund_ledgers(settings):
		if not accounts:
			continue
		out[fund][channel] += flt(frappe.db.sql(
			"""select coalesce(sum(debit) - sum(credit), 0) from `tabGL Entry`
			where is_cancelled = 0 and account in %(accounts)s and posting_date between %(from)s and %(to)s""",
			{"accounts": tuple(accounts), "from": from_date, "to": to_date})[0][0])
	return out


def collections_by_fund(from_date, to_date, settings=None):
	return {f: sum(by.values()) for f, by in collections_by_channel(from_date, to_date, settings).items()}


def lines_in_range(from_date, to_date):
	"""Counted (not cancelled, not voided) lines of the range."""
	return [ln for ln in fin.collect_lines(from_date=from_date, to_date=to_date, include_cancelled=False) if ln.counted]


def is_before(ln, start):
	"""A monthly document belongs wholly to the range its month is in, so the
	month of the start date is never "before"; direct payables go by date."""
	if ln.kind == "direct_payable":
		return ln.due < start
	return (ln.year, ln.m_idx) < (start.year, start.month)


def committed(lines, all_lines, from_date, to_date):
	"""{fund: {cash, cashless}} the lines take from each fund. A line counts on
	the account it is charged to; when a creditor's line was repaid from the
	other kind of account, that part moves there, on the day it was repaid."""
	out = {f: dict.fromkeys(yo.CHANNELS, 0.0) for f in fin.FUNDS}
	for ln in lines:
		out[ln.fund][yo.channel_of(ln.source)] += ln.amount
	owing = {ln.payable: ln for ln in all_lines if ln.payable}
	for payable, account, amount in cred.repaid(owing, from_date, to_date):
		ln = owing[payable]
		out[ln.fund][yo.channel_of(ln.source)] -= flt(amount)
		out[ln.fund][yo.channel_of(account)] += flt(amount)
	return out


def books_before(start, lines, settings=None):
	"""Collected − committed before a date, per fund, by the books alone:
	{fund: {cash, cashless}}."""
	end = str(add_days(start, -1))
	coll = collections_by_channel(LONG_AGO, end, settings)
	gone = committed([ln for ln in lines if is_before(ln, start) and ln.year >= getdate(BOOKS_START).year], lines, LONG_AGO, end)
	return {f: {ch: coll[f][ch] - gone[f][ch] for ch in yo.CHANNELS} for f in fin.FUNDS}


def declared_difference(year, lines, settings=None):
	"""What the Year Opening in force in `year` declares on top of (or below)
	the books, {fund: {cash, cashless}}, and that opening."""
	opening = yo.latest(year)
	if not opening:
		return {f: dict.fromkeys(yo.CHANNELS, 0.0) for f in fin.FUNDS}, None
	in_books = books_before(getdate(f"{opening.year}-01-01"), lines, settings)
	white_gift = yo.white_gift_collected(opening.year - 1)
	return {f: {ch: flt(flt((opening.funds.get(f) or {}).get(ch)) + (white_gift[ch] if f == "White Gift" else 0) - in_books[f][ch], 2)
				for ch in yo.CHANNELS} for f in fin.FUNDS}, opening


def reimbursed_by_fund(from_date, to_date):
	"""{fund: {cash, cashless}} paid back to creditors from the funds' accounts."""
	out = {f: dict.fromkeys(yo.CHANNELS, 0.0) for f in fin.FUNDS}
	for acc, amt in cred.reimbursed_by_account(from_date, to_date).items():
		out[fin.fund_for_source(acc)][yo.channel_of(acc)] += flt(amt)
	return out


def white_gift_beginning(from_date, beginning, settings=None):
	"""Last year's White Gift and what was left from before it, for a range
	that starts on January 1 (otherwise the split means nothing).
	beginning: {cash, cashless, total}"""
	start = getdate(from_date)
	if (start.month, start.day) != (1, 1):
		return None
	year = start.year - 1
	collected = collections_by_channel(f"{year}-01-01", f"{year}-12-31", settings)["White Gift"]
	collected["total"] = sum(collected.values())
	left = {k: flt(beginning[k] - collected[k], 2) for k in beginning}
	return {"year": year, "collected": collected["total"], "left_from_earlier": left["total"],
			"by_channel": {ch: {"collected": collected[ch], "left_from_earlier": left[ch]} for ch in yo.CHANNELS}}


def compute(from_date, to_date, with_comments=True):
	from_date, to_date = str(getdate(from_date)), str(getdate(to_date))
	# Averages: months up to the current month when the range is still running
	months = fin.average_months(from_date, to_date)
	settings = frappe.get_single("Church Management Settings")

	coll_ch = collections_by_channel(from_date, to_date, settings)
	coll = {f: sum(by.values()) for f, by in coll_ch.items()}
	start = getdate(from_date)
	everything = lines_in_range(min(BOOKS_START, from_date), to_date)
	before = [ln for ln in everything if is_before(ln, start)]
	lines = [ln for ln in everything if not is_before(ln, start)]
	day_before = str(add_days(getdate(from_date), -1))
	coll_before = collections_by_channel(LONG_AGO, day_before, settings)
	declared, opening = declared_difference(start.year, everything, settings)
	# A range that runs into a year with its own opening picks up that year's difference too
	declared_by_end, _o = declared_difference(getdate(to_date).year, everything, settings)

	def total(rows):
		return sum(r.amount for r in rows)

	disb = {f: total(r for r in lines if r.fund == f) for f in fin.FUNDS}
	by_purpose, general_by_purpose, by_dept = {}, {}, {}
	for r in lines:
		p = r.purpose or "No Purpose"
		d = r.department or "No Department"
		by_purpose[p] = by_purpose.get(p, 0.0) + r.amount
		if r.fund == "General":
			general_by_purpose[p] = general_by_purpose.get(p, 0.0) + r.amount
		dd = by_dept.setdefault(d, {"department": d, "total": 0.0, "purposes": {}})
		dd["total"] += r.amount
		dd["purposes"][p] = dd["purposes"].get(p, 0.0) + r.amount

	# Each fund's cash and its cashless money on their own; the fund is their sum
	gone = committed(lines, everything, from_date, to_date)
	gone_before = committed(before, everything, LONG_AGO, day_before)
	reimbursed = reimbursed_by_fund(from_date, to_date)
	reimbursed_before = reimbursed_by_fund(LONG_AGO, day_before)
	# Old debts recorded after the opening was confirmed: no fund pays them
	late = yo.late_payables(getdate(to_date).year)
	payable_names = [r.payable for r in everything if r.payable and r.claimed and r.payable not in late]
	owed = cred.outstanding_as_of(to_date, payable_names) if payable_names else {}

	def part(f, ch):
		mine = [r for r in lines if r.fund == f and yo.channel_of(r.source) == ch]
		mine_before = [r for r in before if r.fund == f and yo.channel_of(r.source) == ch]
		beginning = flt(coll_before[f][ch] - gone_before[f][ch] + declared[f][ch], 2)
		adjustment = flt(declared_by_end[f][ch] - declared[f][ch], 2)
		paid_out = total(r for r in mine if r.cash_out) + reimbursed[f][ch]
		cash = flt(coll_before[f][ch] - total(r for r in mine_before if r.cash_out) - reimbursed_before[f][ch] + coll_ch[f][ch]
				   - paid_out + declared_by_end[f][ch] - total(r for r in mine + mine_before if r.payable in late), 2)
		pending, pending_before = total(r for r in mine if r.pending), total(r for r in mine_before if r.pending)
		owes = sum(flt(owed.get(r.payable)) for r in mine + mine_before if r.payable)
		return {
			"beginning": beginning, "collections": coll_ch[f][ch], "disbursements": gone[f][ch],
			"net": flt(coll_ch[f][ch] - gone[f][ch], 2), "adjustment": adjustment,
			"balance": flt(beginning + coll_ch[f][ch] - gone[f][ch] + adjustment, 2),
			"paid_out": paid_out, "cash_balance": cash, "pending": pending, "pending_before": pending_before, "owed": owes,
			"after_pending_and_payables": flt(cash - pending - pending_before - owes, 2),
		}

	funds = []
	for f in fin.FUNDS:
		by = {ch: part(f, ch) for ch in yo.CHANNELS}
		row = {k: flt(sum(p[k] for p in by.values()), 2) for k in by["cash"]}
		funds.append({
			"fund": f, **row, "by_channel": by,
			"avg_collections": round(row["collections"] / months, 2), "avg_disbursements": round(row["disbursements"] / months, 2),
			"avg_net": round(row["net"] / months, 2),
		})
	begin = {x["fund"]: x["beginning"] for x in funds}

	coll_total, disb_total = sum(coll.values()), sum(disb.values())
	out = {
		"from_date": from_date, "to_date": to_date, "months": months,
		"period": fin.period_label(from_date, to_date),
		"beginning": {"total": flt(sum(begin.values()), 2), "by_fund": begin,
					  "opening_year": opening.year if opening else None,
					  "white_gift": white_gift_beginning(from_date, {
						  "total": begin["White Gift"], **{ch: p["beginning"] for ch, p in funds[-1]["by_channel"].items()}}, settings)},
		"collections": {"total": coll_total, "by_fund": coll},
		"disbursements": {
			"total": disb_total, "by_fund": disb,
			"general_by_purpose": dict(sorted(general_by_purpose.items())),
		},
		"surplus": flt(coll_total - disb_total, 2),
		"balance": {"total": flt(sum(x["balance"] for x in funds), 2), "by_fund": {x["fund"]: x["balance"] for x in funds}},
		"funds": funds,
		"by_channel": {ch: {k: flt(sum(x["by_channel"][ch][k] for x in funds), 2) for k in ("beginning", "collections", "disbursements", "balance")}
					   for ch in yo.CHANNELS},
		"by_department": sorted(
			({**d, "purposes": dict(sorted(d["purposes"].items()))} for d in by_dept.values()),
			key=lambda d: d["department"]),
		"by_purpose": dict(sorted(by_purpose.items())),
		"line_count": len(lines),
	}
	if with_comments:
		out["comments"] = comments(from_date, to_date)
	return out


def comments(from_date, to_date):
	if not fin.schema_ready():
		return {f: {"comments": "", "modified": "", "modified_by": None} for f in fin.FUNDS}
	rows = frappe.get_all("Fund Summary Comment", filters={"from_date": from_date, "to_date": to_date},
		fields=["fund", "comments", "modified", "modified_by"])
	by = {r.fund: r for r in rows}
	return {f: {"comments": (by.get(f) or {}).get("comments") or "",
				"modified": str((by.get(f) or {}).get("modified") or ""),
				"modified_by": (by.get(f) or {}).get("modified_by")} for f in fin.FUNDS}
