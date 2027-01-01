"""Finance Report: collections and disbursements of any years, side by side.

Two kinds of records are read:

  from 2026    what the Fund Summary counts: submitted Collections, the
               departments' donations posted to the funds, and the committed
               lines (claimed + unclaimed, not voided) of the monthly
               disbursements plus direct creditor payables
  before 2026  the older documents as they were typed in: Collections, and the
               weekly disbursement documents. They have gaps, so every month
               says how much of it is recorded, and only months that are
               complete in every chosen year are fair to compare

White Gift is a once-a-year collection for the next year's projects. It is
reported on its own and is in none of the other figures.
"""
import re

import frappe
from frappe.utils import flt, getdate, nowdate

from church_management.church_management import finance as fin
from church_management.church_management import fund_summary

# label: the Collection's total fields, cash and cashless
TYPES = {
	"Tithes": ("tithes_total", "tithes_total_cls"),
	"Offering": ("offering_total", "offering_total_cls"),
	"Loose": ("loose_collection", "loose_collection_cls"),
	"Sunday School": ("sunday_school_collection",),
	"Mission": ("mission_total", "mission_total_cls"),
	"Benevolence": ("benevolence_collection", "benevolence_collection_cls"),
}
DONATIONS = "Department Donations"  # in no Collection: posted straight to a fund's account
BOOKS_YEAR = getdate(fund_summary.BOOKS_START).year


def years():
	"""Years with any record, newest first."""
	return sorted({int(y) for (y,) in frappe.db.sql(
		"""select year(`date`) from tabCollection where docstatus < 2 and `date` is not null
		union select year_recorded from tabDisbursement where docstatus < 2 and year_recorded > 0""") if y}, reverse=True)


def _donations(year):
	"""{month: amount} the books hold on the funds' accounts beyond the Collections."""
	accounts = [a for _l, accs, _c, _ch, fund in fin.fund_ledgers() if fund != "White Gift" for a in accs]
	if year < BOOKS_YEAR or not accounts:
		return {}
	return dict(frappe.db.sql(
		"""select month(g.posting_date), sum(g.debit) - sum(g.credit) from `tabGL Entry` g
		where g.is_cancelled = 0 and g.account in %s and year(g.posting_date) = %s and not exists (
			select 1 from tabCollection c where c.journal_entry = g.voucher_no and c.docstatus = 1)
		group by 1""", (tuple(accounts), year)))


def _collections(year):
	"""{month: {"by": {type: amount}, "days": dates with a service}}"""
	sums = ", ".join(f"sum({' + '.join(f'ifnull({f}, 0)' for f in fields)})" for fields in TYPES.values())
	rows = frappe.db.sql(
		f"""select month(`date`), count(distinct date(`date`)), {sums} from tabCollection
		where docstatus in %s and year(`date`) = %s group by 1""", ((1,) if year >= BOOKS_YEAR else (0, 1), year))
	return {r[0]: {"by": {t: flt(a, 2) for t, a in zip(TYPES, r[2:])}, "days": r[1]} for r in rows}


def _old_disbursements(year):
	"""Weekly documents. One is filed under the wrong month, so the month in
	the name ("March-2025-Week-3") goes before the one in its field."""
	out = {}
	for name, month, source, purpose, amount in frappe.db.sql(
		"""select d.name, d.month_recorded, c.source, c.purpose, c.disbursed_amount
		from `tabDisbursement Item` c join tabDisbursement d on d.name = c.parent
		where d.docstatus < 2 and d.year_recorded = %s and c.parenttype = 'Disbursement'""", year):
		named = re.match(r"([A-Z][a-z]+)-\d{4}-Week", name)
		m = fin.month_index(named.group(1) if named else month) or fin.month_index(month)
		if not m:
			continue
		rec = out.setdefault(m, {"by": {}, "white_gift": 0.0, "docs": set()})
		rec["docs"].add(name)
		if "White Gift" in (source or ""):
			rec["white_gift"] += flt(amount)
		else:
			p = purpose or "No Purpose"
			rec["by"][p] = rec["by"].get(p, 0.0) + flt(amount)
	return out


def _disbursements(year):
	out = {}
	for ln in fund_summary.lines_in_range(f"{year}-01-01", f"{year}-12-31"):
		rec = out.setdefault(ln.m_idx, {"by": {}, "white_gift": 0.0})
		if ln.fund == "White Gift":
			rec["white_gift"] += ln.amount
		else:
			p = ln.purpose or "No Purpose"
			rec["by"][p] = rec["by"].get(p, 0.0) + ln.amount
	return out


def _coverage(year, month, rec, recorded):
	"""(none / part / full, Sundays recorded, Sundays in the month)."""
	today, weeks = getdate(nowdate()), len(fin.sundays(year, month))
	if (year, month) > (today.year, today.month) or not rec:
		return {"state": "none", "recorded": 0, "weeks": weeks}
	if (year, month) == (today.year, today.month):
		return {"state": "part", "recorded": recorded, "weeks": weeks, "running": True}
	return {"state": "full" if recorded is None or recorded >= weeks else "part", "recorded": recorded, "weeks": weeks}


def _white_gift(year):
	collected = fund_summary.collections_by_fund(f"{year}-01-01", f"{year}-12-31")["White Gift"]
	return flt(collected, 2) or None


def year_data(year):
	coll, donations = _collections(year), _donations(year)
	disb = _disbursements(year) if year >= BOOKS_YEAR else _old_disbursements(year)
	months = []
	for m in range(1, 13):
		c, d = coll.get(m), disb.get(m)
		by_c = {**(c or {}).get("by", {}), DONATIONS: flt(donations.get(m), 2)}
		by_d = {k: flt(v, 2) for k, v in (d or {}).get("by", {}).items()}
		months.append({
			"month": m,
			"collections": flt(sum(by_c.values()), 2), "by_type": by_c,
			"disbursements": flt(sum(by_d.values()), 2), "by_purpose": by_d,
			"white_gift_spent": flt((d or {}).get("white_gift"), 2),
			"collections_cover": _coverage(year, m, c, c["days"] if c else 0),
			"disbursements_cover": _coverage(year, m, d, len(d["docs"]) if d and "docs" in d else None),
		})
	return {"year": year, "months": months, "white_gift_collected": _white_gift(year)}


def compute(chosen=None):
	"""chosen: years to report; the last two complete years when left out."""
	have = years()
	this_year = getdate(nowdate()).year
	picked = sorted({int(y) for y in chosen or []} & set(have))
	if not picked:
		picked = sorted([y for y in have if y < this_year][:2] or have[:1])
	return {"years": have, "chosen": picked, "types": [*TYPES, DONATIONS], "data": [year_data(y) for y in picked]}
