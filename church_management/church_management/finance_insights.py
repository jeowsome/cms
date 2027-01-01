"""Insights of the Finance Report page: what a year's figures say, in plain words.

One year at a time, from January to its last finished month. Everything is a
fixed rule over figures the other reports already show, so the same records
always give the same insights:

  fund_summary     what each fund received, used and has left
  finance_report   collections by type and disbursements per month, any year
  Printed Finance Report   the yearly reports, as printed
  Year Opening     the money counted when the next year starts

Tones: act (decide something now), watch, good, note (useful to know).
"""
import calendar
from statistics import mean, median

import frappe
from frappe.utils import flt, getdate, nowdate

from church_management.church_management import finance as fin
from church_management.church_management import finance_report, fund_summary
from church_management.church_management import year_opening as yo

GENERAL = ("Tithes", "Offering", "Loose", "Sunday School")
FIXED = ("Allowance", "Rent", "Government", "13th Month")  # promised before the year starts
TONES = ("act", "watch", "good", "note")
WG = "White Gift"
# The printed reports' names for what the system records
PRINTED = {"Allowance": "Worker’s Allowance", "Mission Support": "Mission Support", "Rent": "Rent",
		   "13th Month": "13th Month", "Government": "Gov’t Contributions"}


def peso(v):
	return f"{'−' if flt(v) < 0 else ''}₱{abs(flt(v)):,.0f}"


def _n(count, word):
	return f"{count} {word}{'' if count == 1 else 's'}"


def _pct(v):
	return f"{abs(v):.1f}%" if abs(v) < 10 else f"{abs(v):.0f}%"


def _change(now, then):
	return (now - then) / then * 100 if then else None


def _names(months):
	return [calendar.month_name[m] for m in months]


def _and(words):
	words = [str(w) for w in words]
	return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1] if words else ""


def _ranks(values):
	order = sorted(values)
	return [order.index(v) + (order.count(v) - 1) / 2 for v in values]


def correlation(pairs):
	"""How far two figures rise and fall together, -1 to 1 (Spearman: by rank,
	so that one very big month does not decide it). None when too few."""
	if len(pairs) < 6:
		return None
	pairs = list(zip(_ranks([p[0] for p in pairs]), _ranks([p[1] for p in pairs])))
	mx, my = mean(p[0] for p in pairs), mean(p[1] for p in pairs)
	xx, yy = sum((p[0] - mx) ** 2 for p in pairs), sum((p[1] - my) ** 2 for p in pairs)
	return sum((x - mx) * (y - my) for x, y in pairs) / (xx * yy) ** 0.5 if xx and yy else None


# ------------------------------------------------------------------ what is read

def printed_reports():
	out = {}
	for name in frappe.get_all("Printed Finance Report", pluck="name"):
		d = frappe.get_doc("Printed Finance Report", name)
		lines = {s: {r.item: flt(r.amount) for r in d.lines if r.section == s} for s in ("Collection", "Expense")}
		out[d.year] = frappe._dict(
			year=d.year, collected=flt(d.collected), white_gift=flt(d.white_gift), spent=flt(d.spent),
			on_hand=flt(d.money_on_hand), final=bool(d.breakdown_final), coll=lines["Collection"], exp=lines["Expense"],
			services=sum(lines["Collection"].get(t, 0) for t in finance_report.TYPES))
	return out


def last_month(year, today=None):
	"""The last finished month of a year, 0 when January still runs."""
	today = getdate(today or nowdate())
	return 12 if year < today.year else today.month - 1 if year == today.year else 0


def years(today=None):
	"""Years the insights can cover: kept in the system, one month finished."""
	return [y for y in finance_report.years() if y >= finance_report.BOOKS_YEAR and last_month(y, today)]


def _services(data, months):
	"""Given in the services: every type of a Collection."""
	return sum(data["months"][m - 1]["by_type"].get(t, 0) for m in months for t in finance_report.TYPES)


def _general(data, months):
	return sum(data["months"][m - 1]["by_type"].get(t, 0) for m in months for t in GENERAL)


def _full(data, months, what):
	return all(data["months"][m - 1][what + "_cover"]["state"] == "full" for m in months)


def _spent(year, months, data, printed):
	"""(amount without White Gift, where it was read) of the same months, or (None, None)."""
	if year in data and _full(data[year], months, "disbursements"):
		return sum(data[year]["months"][m - 1]["disbursements"] for m in months), "system"
	p = printed.get(year)
	if p and len(months) == 12 and WG in p.exp:
		return p.spent - p.exp[WG], "printed"
	return None, None


# ------------------------------------------------------------------ the insights

def build(year, data, printed, books, lines, months):
	"""Everything the page says about `year`, from figures already read."""
	funds = {f["fund"]: f for f in books["funds"]}
	now, n = data[year], len(months)
	whole = n == 12
	gen, mis = funds["General"], funds["Mission"]
	sundays = sum(len(fin.sundays(year, m)) for m in months)
	need_sunday, need_month = gen["disbursements"] / sundays, gen["disbursements"] / n
	services = _services(now, months)
	spent = sum(now["months"][m - 1]["disbursements"] for m in months)
	received = sum(now["months"][m - 1]["collections"] for m in months)
	when = f"{year}" if whole else f"January to {calendar.month_name[months[-1]]} {year}"
	out, ask = [], []

	def add(key, tone, value, title, text, source):
		out.append({"key": key, "tone": tone, "value": value, "title": title, "text": text, "source": source})

	# How long the General Fund can go on by itself
	held = gen["balance"] / need_sunday if need_sunday else 0
	month_sundays = 52 / 12
	lasts = "nothing" if held <= 0 else "less than one Sunday" if held < 1 else f"about {held:.0f} Sunday{'s' if round(held) != 1 else ''}"
	add("cushion", "act" if held < 2 else "watch" if held < month_sundays else "good", peso(gen["balance"]),
		f"The General Fund can cover {lasts}",
		f"That is what is left after {when}. It needs about {peso(need_sunday)} every Sunday, so one month in reserve would be {peso(need_month)}.",
		["Fund Summary"])
	if held < month_sundays:
		save = (need_month - max(0, gen["balance"])) / 12
		ask.append({"title": "How can we build one month in reserve for the General Fund?",
					"text": f"It has {peso(gen['balance'])}. Setting aside {peso(save)} a month would reach {peso(need_month)} in a year."})

	# What is promised before any money comes in
	purposes = {}
	for ln in lines:
		if ln.fund == "General":
			purposes[ln.purpose or "No Purpose"] = purposes.get(ln.purpose or "No Purpose", 0.0) + ln.amount
	fixed = sum(purposes.get(p, 0) for p in FIXED)
	if gen["collections"]:
		share = fixed / gen["collections"] * 100
		add("fixed", "act" if share >= 95 else "watch" if share >= 80 else "good", f"₱{share:.0f} of ₱100",
			"is already promised when it comes in",
			f"Allowances, rent, government payments and 13th month pay took {peso(fixed)} of the {peso(gen['collections'])} the General Fund received. Activities and everything else share the rest.",
			["Disbursement", "Collection"])

	# Giving, against the same months of the year before
	before = data.get(year - 1)
	if before and _full(before, months, "collections"):
		last = _services(before, months)
		c = _change(services, last)
		add("giving", "good" if c >= 0 else "watch" if c > -5 else "act", f"{'+' if c >= 0 else '−'}{_pct(c)}",
			"Giving in the services " + ("grew" if c >= 0.5 else "went down" if c <= -0.5 else "stayed the same"),
			f"{peso(services)} in {when}, against {peso(last)} in the same months of {year - 1}." if not whole else
			f"{peso(services)} in {year}, against {peso(last)} in {year - 1}.", ["Collection"])

	# Spending, against the same months of the year before
	was, source = _spent(year - 1, months, data, printed)
	if was:
		c, p = _change(spent, was), printed.get(year - 1)
		more = ""
		if source == "printed" and not p.final:
			more = f" The {year - 1} breakdown was never finished, so we cannot say which costs changed."
		grew = _change(services, _services(before, months)) if before else None
		add("spending", "good" if c <= max(0, grew or 0) else "watch" if c < 10 else "act", f"{'+' if c >= 0 else '−'}{_pct(c)}",
			"We spent " + ("more" if c >= 0 else "less") + " than the year before",
			f"{peso(spent)} in {when}, against {peso(was)}{' in the ' + str(year - 1) + ' printed report' if source == 'printed' else ''}. White Gift is not counted.{more}",
			["Disbursement", "Printed Finance Report"] if source == "printed" else ["Disbursement"])

	# Months that used more than they received
	out_by = {m: sum(ln.amount for ln in lines if ln.fund == "General" and ln.m_idx == m) for m in months}
	in_by = {m: _general(now, [m]) for m in months}
	short = [m for m in months if out_by[m] > in_by[m] + 0.5]
	if short:
		worst = max(short, key=lambda m: out_by[m] - in_by[m])
		add("short_months", "watch" if len(short) * 4 >= n else "note", f"{len(short)} of {n}",
			"months used more than the General Fund received",
			f"{_and(_names(short))}. {calendar.month_name[worst]} was the widest, by {peso(out_by[worst] - in_by[worst])}. The other months made up for {'it' if len(short) == 1 else 'them'}."
			if gen["net"] >= 0 else f"{_and(_names(short))}. {calendar.month_name[worst]} was the widest, by {peso(out_by[worst] - in_by[worst])}.",
			["Collection", "Disbursement"])

	# Mission
	if mis["collections"]:
		past = [y for y, p in sorted(printed.items()) if y < year and p.exp.get("Mission Support") and p.coll.get("Mission")
				and p.coll["Mission"] + p.coll.get("Mission Donations", 0) < p.exp["Mission Support"]]
		up = mis["net"] >= 0
		add("mission", "good" if up else "watch", peso(abs(mis["net"])), "more was given for missions than we used" if up else "more was used for missions than was given",
			f"It received {peso(mis['collections'])} and used {peso(mis['disbursements'])}." + (
				f" In {_and(past)}, mission support was more than what was given for it." if past and up else ""),
			["Fund Summary"] + (["Printed Finance Report"] if past and up else []))
		if mis["balance"] > mis["disbursements"] / n * 3 and mis["disbursements"]:
			ask.append({"title": f"Which missions should the {peso(mis['balance'])} support?",
						"text": f"The Mission Fund holds about {mis['balance'] / (mis['disbursements'] / n):.0f} months of its usual support."})

	# White Gift, collected once at the end of a year
	gift = flt(now["white_gift_collected"])
	if whole and gift:
		old = printed[year - 1].white_gift if year - 1 in printed else flt(data[year - 1]["white_gift_collected"]) if year - 1 in data else 0
		c = _change(gift, old)
		if c is not None:
			add("white_gift", "good" if c >= 0 else "watch", peso(gift), f"White Gift {'grew' if c >= 0 else 'went down'} {_pct(c)}",
				f"It was {peso(old)} in {year - 1}{', as printed' if year - 1 in printed else ''}. This is for the projects of {year + 1}.", ["White Gift"])
		ask.append({"title": f"Which White Gift projects come first in {year + 1}?",
					"text": f"{peso(funds[WG]['balance'])} is available for them."})

	# Where the giving comes from
	tithes = sum(now["months"][m - 1]["by_type"].get("Tithes", 0) for m in months)
	if services:
		add("tithes", "note", f"₱{tithes / services * 100:.0f} of ₱100", "given in the services is tithes",
			"When tithes change, the whole budget changes with them, so they are the first figure to check every month.", ["Collection"])

	# High and low months over the years that are complete
	heat = {y: [_services(d, [m]) for m in range(1, 13)] for y, d in data.items() if _full(d, range(1, 13), "collections")}
	season = None
	if len(heat) >= 3:
		level = [mean(v[m] / (sum(v) / 12) for v in heat.values()) for m in range(12)]
		hi, lo = level.index(max(level)), min(level)
		lows = [m for m in range(12) if level[m] <= lo + 0.03][:3]  # a near tie is a tie
		season = {"years": sorted(heat), "level": [round(x, 3) for x in level]}
		add("season", "note", _and([calendar.month_abbr[m + 1] for m in lows]), "are usually our lowest months" if len(lows) > 1 else "is usually our lowest month",
			f"Over {len(heat)} complete years, giving in the services is about {(1 - mean(level[m] for m in lows)) * 100:.0f}% below an average month. {calendar.month_name[hi + 1]} is the highest, {(level[hi] - 1) * 100:.0f}% above average.",
			["Collection"])

	# Do the two reports move together?
	dots = [{"year": y, "month": m["month"], "collections": m["collections"], "disbursements": m["disbursements"]}
			for y, d in sorted(data.items()) for m in d["months"]
			if m["collections_cover"]["state"] == m["disbursements_cover"]["state"] == "full"]
	r = correlation([(d["collections"], d["disbursements"]) for d in dots])
	if r is not None:
		strong = "move together" if r >= 0.6 else "move together a little" if r >= 0.3 else "do not move together" if r > -0.3 else "move in opposite directions"
		over = sum(d["disbursements"] > d["collections"] for d in dots)
		add("together", "note", f"{r:.2f}", f"Collections and spending {strong}",
			f"1 means they always rise and fall together, 0 means not at all. In {over} of the {len(dots)} fully recorded months, we spent more than was given. " + (
				"Our costs stay about the same whether a month is high or low, so a low month is felt right away." if r < 0.3 else
				"Costs follow giving only partly, so a low month can still be an expensive one." if r < 0.6 else
				"We tend to spend more in the months when more is given."),
			["Collection", "Disbursement"])

	# Costs that can be prepared for
	bonus = purposes.get("13th Month", 0)
	if whole and bonus:
		paid = {m: sum(ln.amount for ln in lines if ln.fund == "General" and ln.purpose == "13th Month" and ln.m_idx == m) for m in months}
		top = max(paid, key=paid.get)
		once = f", {'all' if paid[top] > bonus - 0.5 else 'most'} of it in {calendar.month_name[top]}" if paid[top] >= bonus / 2 else ""
		ask.append({"title": f"Should we save {peso(bonus / 12)} a month for 13th month pay?",
					"text": f"It took {peso(bonus)} in {year}{once}."})

	# If giving next year is as low as the lowest of the last three
	plan = None
	if whole:
		low = {y: _general(d, range(1, 13)) for y, d in data.items() if year - 2 <= y <= year and _full(d, range(1, 13), "collections")}
		if len(low) >= 2:
			y_low = min(low, key=low.get)
			other = gen["disbursements"] - fixed
			plan = {"year": year + 1, "low_year": y_low, "low": flt(low[y_low], 2), "usual": flt(median(low.values()), 2), "fixed": flt(fixed, 2),
					"other": flt(other, 2), "room": flt(low[y_low] - fixed, 2), "gap": flt(low[y_low] - fixed - other, 2),
					"five_sundays": [m for m in range(1, 13) if len(fin.sundays(year + 1, m)) == 5]}
			if plan["gap"] < 0:
				add("stress", "watch" if -plan["gap"] < gen["balance"] else "act", peso(-plan["gap"]),
					f"short in {year + 1}, if giving is as low as in {y_low}",
					f"The General Fund received {peso(plan['low'])} in {y_low}. With the same costs as {year}, that would not be enough.",
					["Collection", "Disbursement"])

	out.sort(key=lambda i: TONES.index(i["tone"]))
	ratio = gen["net"] / gen["collections"] if gen["collections"] else 0
	verdict = ("Yes. We lived within our giving, with room to spare" if ratio >= 0.05 and held >= month_sundays else
			   "Yes. We covered our needs, with little to spare" if ratio >= 0 else
			   "We used savings to cover our needs" if gen["balance"] >= 0 else
			   "No. We spent more than we had")
	return {
		"year": year, "whole": whole, "until": calendar.month_name[months[-1]], "verdict": verdict, "insights": out, "questions": ask, "plan": plan,
		"totals": {"began": books["beginning"]["total"], "received": flt(received, 2), "spent": flt(books["disbursements"]["total"], 2),
				   "new_gift": gift, "left": flt(books["balance"]["total"] - gift, 2), "services": flt(services, 2),
				   "donations": flt(received - services, 2), "need_sunday": flt(need_sunday, 2), "got_sunday": flt(gen["collections"] / sundays, 2)},
		"spent_by": _by_purpose(lines), "flow": _flow(now, months, lines, books), "dots": dots, "r": None if r is None else round(r, 2),
		"season": season, "heat": [{"year": y, "month": m["month"], "amount": flt(_services(d, [m["month"]]), 2), "state": m["collections_cover"]["state"]}
								   for y, d in sorted(data.items()) for m in d["months"]],
		"funds": [{k: funds[f][k] for k in ("fund", "beginning", "collections", "disbursements", "balance")} for f in fin.FUNDS],
	}


def _by_purpose(lines):
	out = {}
	for ln in lines:
		p = ln.purpose or "No Purpose"
		out[p] = flt(out.get(p, 0) + ln.amount, 2)
	return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def _flow(now, months, lines, books):
	"""Links of the money flow: [from, to, amount]. Giving → fund → purpose or left.
	White Gift just collected goes straight to what is left, as it is for next year."""
	links = []
	home = {**{t: "General" for t in GENERAL}, "Mission": "Mission", "Benevolence": "Benevolence", finance_report.DONATIONS: "Mission"}
	for t, fund in home.items():
		links.append([f"in:{t}", f"fund:{fund}", sum(now["months"][m - 1]["by_type"].get(t, 0) for m in months)])
	for f in books["funds"]:
		name = f["fund"]
		links.append(["in:Left from before", f"fund:{name}", max(0, f["beginning"])])
		if name == WG:
			links.append(["in:White Gift", "fund:White Gift", f["collections"]])
		links.append([f"fund:{name}", "out:Left", max(0, f["balance"])])
		links.append(["in:Short", f"fund:{name}", max(0, -f["balance"])])
		by = _by_purpose([ln for ln in lines if ln.fund == name])
		for p, v in by.items():
			links.append([f"fund:{name}", f"out:{p}", v])
	return [[a, b, flt(v, 2)] for a, b, v in links if flt(v, 2) > 0]


# ------------------------------------------------------------------ do the reports agree?

def agreement(data, printed):
	"""Per year: the printed report against the system's own records."""
	out = []
	for y in sorted(set(data) | set(printed)):
		d, p = data.get(y), printed.get(y)
		row = {"year": y, "printed": bool(p), "final": bool(p and p.final),
			   "services": None, "services_printed": p.services if p and p.services else None,
			   "spent": None, "spent_printed": p.spent if p else None, "months": None}
		if d:
			row["services"] = flt(_services(d, range(1, 13)), 2)
			row["spent"] = flt(sum(m["disbursements"] + m["white_gift_spent"] for m in d["months"]), 2)
			row["months"] = {w: [m[w + "_cover"]["state"] for m in d["months"]] for w in ("collections", "disbursements")}
		out.append(row)
	return out


def chain(printed, year, books):
	"""Follow the money from the last printed "money on hand" to the count that
	opened the next year. What is left over is money the reports do not explain."""
	start = max((y for y, p in printed.items() if p.on_hand and y < year), default=None)
	counted = yo.confirmed(year + 1)
	if start is None or not counted:
		return None
	steps, total = [], printed[start].on_hand
	for y in range(start + 1, year):
		if y not in printed:
			return None
		steps.append({"year": y, "in": printed[y].collected, "out": printed[y].spent, "source": "printed"})
	steps.append({"year": year, "in": books["collections"]["total"], "out": books["disbursements"]["total"], "source": "system"})
	total += sum(s["in"] - s["out"] for s in steps)
	declared = sum(flt(f.cash) + flt(f.cashless) for f in counted.funds.values())
	aside = sum(flt(v) for v in frappe.db.get_value("Year Opening", counted.name, ["cash_discrepancy", "gcash_discrepancy"]))
	money = declared + sum(yo.white_gift_collected(year).values()) + aside
	return {"from": start, "start": printed[start].on_hand, "steps": steps, "expected": flt(total, 2), "counted": flt(money, 2), "difference": flt(money - total, 2)}


# ------------------------------------------------------------------ before a year is closed

def checks(year, today=None):
	"""What to finish so the year's report can be trusted. Each: what it is, if
	it is done, the record it is about and where to fix it."""
	today = getdate(today or nowdate())
	last, until = last_month(year, today), min(today, getdate(f"{year}-12-31"))
	span = (f"{year}-01-01", f"{year}-12-31 23:59:59")
	out = []

	def add(key, ok, label, detail, doctype, route):
		out.append({"key": key, "ok": bool(ok), "label": label, "detail": detail, "doctype": doctype, "route": route})

	have = {getdate(d) for (d,) in frappe.db.sql("select distinct date(`date`) from tabCollection where docstatus < 2 and `date` between %s and %s", span)}
	missing = [d for m in range(1, 13) for d in fin.sundays(year, m) if getdate(d) < until and getdate(d) not in have]
	add("sundays", not missing, "Every Sunday has a collection",
		"Missing: " + ", ".join(f"{getdate(d):%b} {getdate(d).day}" for d in missing[:8]) + (f" and {len(missing) - 8} more" if len(missing) > 8 else "") + ". If there was no service, leave a note for the report."
		if missing else "No Sunday is missing.", "Collection", "/collections")
	drafts = frappe.db.count("Collection", {"docstatus": 0, "date": ["between", span]})
	add("drafts", not drafts, "Every collection is submitted",
		f"{drafts} still in draft. A draft is not in the fund balances." if drafts else "All of them are in the books.", "Collection", "/collections")
	tally = frappe.db.sql("""select count(*) from tabCollection where docstatus = 1 and `date` between %s and %s and abs(ifnull(tally_total, 0) - ifnull(grand_total, 0)) > 0.5""", span)[0][0]
	add("tally", not tally, "The cash count matches every collection",
		f"{_n(tally, 'collection')} to recount: the bills and coins differ from the envelopes." if tally else "Every cash count agrees with its envelopes.", "Collection", "/collections")
	docs = {fin.month_index(m) for m in frappe.get_all("Disbursement", filters={"year_recorded": year, "docstatus": ["<", 2]}, pluck="month_recorded")}
	gone = [m for m in range(1, last + 1) if m not in docs]
	add("disbursements", not gone, "Every month has a disbursement record",
		f"Missing: {_and(_names(gone))}." if gone else "No finished month is missing.", "Disbursement", "/disbursements")
	lines = fund_summary.lines_in_range(f"{year}-01-01", f"{year}-12-31")
	due = [ln for ln in lines if ln.pending and ln.m_idx <= last]
	add("unclaimed", not due, "Everything is claimed or voided",
		f"Still unclaimed in finished months: {_n(len(due), 'item')}, {peso(sum(ln.amount for ln in due))}." if due else "Nothing from the finished months is waiting.", "Disbursement", "/disbursements")
	vague = [ln for ln in lines if not ln.purpose or ln.purpose in ("Unplanned", "Miscellaneous", "Others", "Other") or not ln.department]
	add("purposes", not vague, "Every expense has a real purpose and department",
		f"Would end up under Miscellaneous: {_n(len(vague), 'item')}, {peso(sum(ln.amount for ln in vague))}." if vague else "Nothing would end up under Miscellaneous.", "Disbursement", "/disbursements")
	owed = frappe.get_all("Creditor Payable", filters={"docstatus": 1, "posting_date": ["<=", f"{year}-12-31"], "outstanding_amount": [">", 0]}, pluck="outstanding_amount")
	add("payables", not owed, "Bills paid for us by others are recorded and repaid",
		f"{peso(sum(owed))} is still owed." if owed else "Nothing is owed on record. Ask the school if it paid anything for the church this year.", "Creditor Payable", "/creditors")
	out_of_books = frappe.db.sql("""select count(*), sum(i.amount_donated) from `tabDonation Item` i join tabDonation d on d.name = i.parent
		where d.year = %s and ifnull(i.journal_entry, '') = ''""", year)[0]
	add("donations", not out_of_books[0], "Department donations are in the report",
		f"Never posted to a fund, so not in any total here: {_n(out_of_books[0], 'donation')}, {peso(out_of_books[1])}. They may be what the printed reports list as Misc. Collection."
		if out_of_books[0] else "All of them are posted to a fund.", "Donation", "/donations")
	gifts = frappe.get_all("White Gift", filters={"docstatus": ["<", 2], "collection_year": year}, pluck="docstatus")
	posted = flt(sum(yo.white_gift_collected(year).values()))
	add("white_gift", posted and 0 not in gifts, "The White Gift count is submitted",
		"A count is still in draft." if 0 in gifts else f"{peso(posted)} is in the books." if posted else "No White Gift is in the books yet.", "White Gift", "/white-gift")
	opening = yo.confirmed(year + 1)
	add("opening", opening, f"The money is counted and the {year + 1} beginning balances are confirmed",
		"Done." if opening else f"Count the cash and GCash on the last Sunday of {year}, then confirm the Year Opening.", "Year Opening", "/year-opening")
	if opening:
		extra = flt(sum(flt(x) for x in frappe.db.get_value("Year Opening", opening.name, ["cash_discrepancy", "gcash_discrepancy"])), 2)
		add("count", abs(extra) < 1, "The count agrees with the books",
			f"{peso(extra)} more was counted than declared. It is held aside on Cash on Hand." if extra > 0 else f"{peso(-extra)} less was counted than declared." if extra else "They agree.", "Held Money Entry", "/cash-on-hand")
	saved = frappe.db.exists("Printed Finance Report", str(year))
	add("printed", saved, "The printed report is saved here", "Done." if saved else "When it is final, save its totals and lines, so next year can be compared with it.",
		"Printed Finance Report", None)
	return out


def compute(year=None, today=None):
	can = years(today)
	if not can:
		return {"years": [], "year": None}
	year = int(year or 0) if int(year or 0) in can else can[0]
	months = list(range(1, last_month(year, today) + 1))
	data = {y: finance_report.year_data(y) for y in finance_report.years() if y <= year}
	printed = printed_reports()
	end = f"{year}-{months[-1]:02d}-{calendar.monthrange(year, months[-1])[1]}"
	books = fund_summary.compute(f"{year}-01-01", end, with_comments=False)
	out = build(year, data, printed, books, fund_summary.lines_in_range(f"{year}-01-01", end), months)
	return {"years": can, **out, "agreement": agreement(data, printed),
			"chain": chain(printed, year, books) if len(months) == 12 else None, "checks": checks(year, today)}
