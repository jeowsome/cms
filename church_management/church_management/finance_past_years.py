"""The Finance Report page for a year before the books were kept in this system.

Those years are told from their printed report, as printed and with White Gift
included, plus the collections recorded here. What a report does not hold (fund
balances, a list of expenses) is left out, never guessed."""
import calendar
from statistics import mean

from church_management.church_management import finance_insights as fi
from church_management.church_management import finance_report

FIXED = ("Worker’s Allowance", "Rent", "Gov’t Contributions", "13th Month")
ALL = range(1, 13)


def _services(year, data, printed):
	"""Given in the services: as printed, else as recorded when complete."""
	p = printed.get(year)
	if p and p.services:
		return p.services
	d = data.get(year)
	return fi._services(d, ALL) if d and fi._full(d, ALL, "collections") else None


def build(year, data, printed):
	p, old, now = printed[year], printed.get(year - 1), data.get(year)
	complete = bool(now) and fi._full(now, ALL, "collections")
	net = p.collected - p.spent
	out = []

	def add(key, tone, value, title, text, source="Printed Finance Report"):
		out.append({"key": key, "tone": tone, "value": value, "title": title, "text": text, "source": [source] if isinstance(source, str) else source})

	def change(c):
		return f"{'+' if c >= 0 else '−'}{fi._pct(c)}"

	add("net", "good" if net >= 0 else "watch", fi.peso(abs(net)), "more was collected than spent" if net >= 0 else "more was spent than collected",
		f"{fi.peso(p.collected)} was collected and {fi.peso(p.spent)} was spent, White Gift included.")

	services, before = _services(year, data, printed), _services(year - 1, data, printed)
	if services and before:
		c = fi._change(services, before)
		add("giving", "good" if c >= 0 else "watch", change(c), "Giving in the services " + ("grew" if c >= 0.5 else "went down" if c <= -0.5 else "stayed the same"),
			f"{fi.peso(services)} in {year}, against {fi.peso(before)} in {year - 1}.", ["Printed Finance Report", "Collection"])
	elif old:
		c = fi._change(p.collected, old.collected)
		add("giving", "good" if c >= 0 else "watch", change(c), "Total collection " + ("grew" if c >= 0.5 else "went down" if c <= -0.5 else "stayed the same"),
			f"{fi.peso(p.collected)} in {year}, against {fi.peso(old.collected)} in {year - 1}, White Gift included.")

	if old:
		split = fi.WG in p.exp and fi.WG in old.exp
		a, b = (p.spent - p.exp[fi.WG], old.spent - old.exp[fi.WG]) if split else (p.spent, old.spent)
		c = fi._change(a, b)
		add("spending", "note" if c < 10 else "watch", change(c), f"We spent {'more' if c >= 0 else 'less'} than the year before",
			f"{fi.peso(a)}, against {fi.peso(b)} in {year - 1}. White Gift is {'not ' if split else ''}counted.")

	general = sum(p.coll.get(t, 0) for t in fi.GENERAL)
	fixed = sum(p.exp.get(t, 0) for t in FIXED)
	if general and fixed:
		share = fixed / general * 100
		add("fixed", "watch" if share >= 80 else "good", f"₱{share:.0f} of ₱100", "was already promised when it came in",
			f"Allowances, rent, government payments and 13th month pay took {'at least ' if not p.final else ''}{fi.peso(fixed)} of the {fi.peso(general)} given for general needs.")

	if p.exp and not p.final:
		misc = p.exp.get("Miscellaneous", 0)
		add("unfinished", "watch", fi.peso(misc), "was never sorted into real expenses",
			"It is under Miscellaneous in the printed report, so the other expenses may be higher than they look.")
	elif p.exp and old and old.exp and old.final:
		moves = {k: p.exp.get(k, 0) - old.exp.get(k, 0) for k in {*p.exp, *old.exp} - {fi.WG, "Miscellaneous"}}
		top = max(sorted(moves), key=moves.get)
		if moves[top] > 0:
			add("rise", "note", f"+{fi.peso(moves[top])}", f"{top} rose the most", f"{fi.peso(p.exp.get(top, 0))} in {year}, against {fi.peso(old.exp.get(top, 0))} in {year - 1}.")

	given, used = p.coll.get("Mission", 0) + p.coll.get("Mission Donations", 0), p.exp.get("Mission Support", 0)
	if given and used:
		add("mission", "good" if given >= used else "watch", fi.peso(abs(given - used)),
			"more was given for missions than we used" if given >= used else "more was used for missions than was given",
			f"{fi.peso(given)} was given, donations included, and {fi.peso(used)} was used for mission support.")

	if old and p.white_gift and old.white_gift:
		c = fi._change(p.white_gift, old.white_gift)
		add("white_gift", "good" if c >= 0 else "watch", fi.peso(p.white_gift), f"White Gift {'grew' if c >= 0 else 'went down'} {fi._pct(c)}",
			f"It was {fi.peso(old.white_gift)} in {year - 1}.")

	if complete:
		by = {m: fi._services(now, [m]) for m in ALL}
		hi, lo, usual = max(by, key=by.get), min(by, key=by.get), mean(by.values())
		add("months", "note", calendar.month_name[lo], "was the lowest month",
			f"{fi.peso(by[lo])} was given in the services, against {fi.peso(usual)} in an average month. {calendar.month_name[hi]} was the highest, with {fi.peso(by[hi])}.", "Collection")

	began = old.on_hand if old and old.on_hand else None
	left = p.on_hand or (began + net if began else None)
	if began and p.on_hand:
		gap = p.on_hand - began - net
		add("follows", "good" if abs(gap) < 1 else "watch", fi.peso(p.on_hand), "was on hand at the end of the year",
			f"It follows from the {year - 1} report: {fi.peso(began)} plus what was collected, less what was spent." if abs(gap) < 1 else
			f"That is {fi.peso(abs(gap))} {'more' if gap > 0 else 'less'} than the {year - 1} report leads to.")

	out.sort(key=lambda i: fi.TONES.index(i["tone"]))
	ratio = net / p.collected
	return {
		"year": year, "past": True, "whole": True, "until": "December", "insights": out,
		"verdict": "Yes. We lived within our giving, with room to spare" if ratio >= 0.05 else "Yes. We covered our needs, with little to spare" if ratio >= 0 else "We used savings to cover our needs",
		"note": f"These figures come from the printed {year} report, White Gift included." + (
			"" if p.exp else " It has only the yearly totals, so there is less to show.") + (
			"" if p.on_hand or not left else " It does not say how much money was left, so that is worked out from the year before."),
		"totals": {"began": began, "received": p.collected, "spent": p.spent, "left": left, "net": net, "new_gift": 0},
		"spent_by": dict(sorted(p.exp.items(), key=lambda kv: -kv[1])), "flow": _flow(p, began, net),
		"heat": [{"year": y, "month": m, "amount": fi._services(d, [m]), "state": d["months"][m - 1]["collections_cover"]["state"]} for y, d in sorted(data.items()) for m in ALL] if complete else [],
		"dots": [], "season": None, "r": None, "funds": [], "plan": None, "questions": [], "chain": None, "checks": [],
		"agreement": fi.agreement(data, {y: r for y, r in printed.items() if y <= year}),
	}


def _flow(p, began, net):
	"""Giving → all the money → uses. Needs both lists of the report; the lines
	are as printed, so a total they do not reach is shown as its own line."""
	if not (p.coll and p.exp):
		return []
	mid = "fund:All"
	links = [[f"in:{'Department Donations' if k == 'Mission Donations' else k}", mid, v] for k, v in p.coll.items()]
	links += [["in:Not listed", mid, p.collected - sum(p.coll.values())], ["in:Left from before", mid, began or 0]]
	links += [[mid, f"out:{k}", v] for k, v in p.exp.items()] + [[mid, "out:Not listed", p.spent - sum(p.exp.values())]]
	left = (began or 0) + net
	links += [[mid, "out:Left", left], ["in:Savings used", mid, -left]]
	return [[a, b, round(v, 2)] for a, b, v in links if round(v, 2) > 0]


def compute(year):
	year, printed = int(year), fi.printed_reports()
	if year not in printed or year >= finance_report.BOOKS_YEAR:
		return None
	return build(year, {y: finance_report.year_data(y) for y in finance_report.years() if y <= year}, printed)
