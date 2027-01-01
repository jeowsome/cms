"""Tests for the finance upgrades: line states (Voided), claim guards and
corrections, the append-only audit log, creditor payables and
reimbursements, and the Fund Summary.

Everything is built in the year 2099 so it never mixes with real data, and
every test is rolled back.

Run: bench --site <test site> run-tests --module church_management.church_management.tests.test_finance_upgrades
"""
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from church_management.api import disbursement as api
from church_management.api import finance as fapi
from church_management.api import held_money as hapi
from church_management.api import printed_reports as papi
from church_management.api import year_opening as yapi
from church_management.church_management import creditors as cred
from church_management.church_management import disbursement_audit as audit
from church_management.church_management import finance as fin
from church_management.church_management import finance_insights
from church_management.church_management import finance_past_years
from church_management.church_management import finance_report
from church_management.church_management import fund_summary
from church_management.church_management import held_money
from church_management.church_management import year_opening as yo
from church_management import white_gift

YEAR = 2099
MONTH = "March"
DOC = f"{MONTH}-{YEAR}"
FROM, TO = f"{YEAR}-03-01", f"{YEAR}-03-31"
GEN_CASH = "General Cash - JBC"
GEN_CASHLESS = "General Cashless - JBC"
BEN_CASH = "Benevolence Cash - JBC"
WG_CASH = "White Gift Cash - JBC"
CREDITOR = "_Test School Creditor"
WORKER = "_Test Finance Worker"
REASON = "Test correction reason"


def _company():
	return frappe.db.get_value("Company", {}, "name")


class TestFinanceUpgrades(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for d in ("Pasig General", "Cainta General", "Mission"):
			if not frappe.db.exists("Department Name", d):
				frappe.get_doc({"doctype": "Department Name", "department_name": d}).insert()
		for p in ("Allowance", "Benevolence", "Rent", "Mission Support", "White Gift Project", "Maintenance"):
			if not frappe.db.exists("Disbursement Purpose", p):
				frappe.get_doc({"doctype": "Disbursement Purpose", "purpose": p, "active": 1}).insert()
		if not frappe.db.exists("Church Worker", WORKER):
			w = frappe.get_doc({"doctype": "Church Worker", "first_name": "_Test", "last_name": "Finance Worker",
								"full_name": WORKER, "active": 1, "disbursement_department": "Cainta General"})
			w.insert()
			frappe.rename_doc("Church Worker", w.name, WORKER, force=True) if w.name != WORKER else None
		if not frappe.db.exists("Creditor", CREDITOR):
			frappe.get_doc({"doctype": "Creditor", "creditor_name": CREDITOR}).insert()
		if frappe.db.exists("Disbursement", DOC):
			frappe.delete_doc("Disbursement", DOC, force=True)

	def tearDown(self):
		frappe.db.rollback()
		frappe.local.cm_finance_ready = False

	# ------------------------------------------------------------ helpers

	def make_doc(self, expenses=None, allowances=None):
		doc = frappe.get_doc({
			"doctype": "Disbursement", "company": _company(), "month_recorded": MONTH, "year_recorded": YEAR,
			"monthly_expense_items": expenses if expenses is not None else [
				{"description": "Test Rent", "amount": 1000, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			],
			"disbursement_item_week_1": allowances or [],
		})
		doc.insert()
		return doc

	def row(self, doc, field="monthly_expense_items", idx=0):
		doc.reload()
		return doc.get(field)[idx]

	def claim(self, doc, row, **kw):
		args = dict(received_by=WORKER, received_date=f"{YEAR}-03-15", source=row.source or GEN_CASH)
		args.update(kw)
		return api.claim_item(doc.name, row.doctype, row.name, **args)

	def log(self, row_name):
		return list(reversed(audit.history(row_name=row_name)))

	def summary(self):
		return fund_summary.compute(FROM, TO, with_comments=False)

	# ------------------------------------------------------------ defaults and required department

	def test_department_defaults_from_worker_and_mission(self):
		doc = self.make_doc(allowances=[
			{"worker": WORKER, "amount": 500, "source": GEN_CASH, "purpose": "Allowance"},
			{"amount": 800, "source": "Mission Cash - JBC", "purpose": "Mission Support"},
		])
		rows = doc.disbursement_item_week_1
		self.assertEqual(rows[0].department, "Cainta General")
		self.assertEqual(rows[1].department, "Mission")

	def test_department_required(self):
		with self.assertRaises(frappe.ValidationError):
			self.make_doc(expenses=[{"description": "No dept", "amount": 10, "source": GEN_CASH, "purpose": "Rent"}])

	def test_white_gift_lines_get_white_gift_project(self):
		doc = self.make_doc(expenses=[{"description": "Repairs", "amount": 10, "source": WG_CASH,
									   "purpose": "Maintenance", "department": "Pasig General"}])
		self.assertEqual(doc.monthly_expense_items[0].purpose, "White Gift Project")

	# ------------------------------------------------------------ claims

	def test_claim_requires_received_by_and_date(self):
		doc = self.make_doc()
		row = self.row(doc)
		row.status = "Claimed"
		row.received_by = WORKER
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_claimed_line_cannot_change_without_edit_claim(self):
		doc = self.make_doc()
		self.claim(doc, self.row(doc))
		doc.reload()
		doc.monthly_expense_items[0].amount = 900
		with self.assertRaises(frappe.ValidationError):
			doc.save()
		doc.reload()
		doc.monthly_expense_items[0].status = "Unclaimed"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_edit_claim_requires_reason_and_keeps_original_amount(self):
		doc = self.make_doc()
		row = self.row(doc)
		self.claim(doc, row)
		with self.assertRaises(frappe.ValidationError):
			api.edit_claim(doc.name, row.name, {"amount": 900}, "")
		api.edit_claim(doc.name, row.name, {"amount": 900, "source": BEN_CASH}, REASON)
		row = self.row(doc)
		self.assertEqual(flt(row.amount), 900)
		self.assertEqual(flt(row.original_amount), 1000)
		self.assertTrue(row.amount_edited)
		entry = self.log(row.name)[-1]
		self.assertEqual(entry.action, "Edit Claim")
		self.assertEqual(entry.reason, REASON)
		changes = frappe.parse_json(entry.changes)
		self.assertEqual(changes["amount"], [1000.0, 900.0])
		self.assertEqual(changes["source"], [GEN_CASH, BEN_CASH])

	def test_reverse_and_reclaim_leaves_full_trail_and_correct_totals(self):
		doc = self.make_doc()
		row = self.row(doc)
		self.claim(doc, row)
		s = self.summary()
		self.assertEqual(s["disbursements"]["total"], 1000)
		self.assertEqual(s["funds"][0]["paid_out"], 1000)  # General is first

		api.reverse_claim(doc.name, row.name, REASON)
		row = self.row(doc)
		self.assertEqual(row.status, "Unclaimed")
		self.assertFalse(row.received_by or row.received_date)
		s = self.summary()
		self.assertEqual(s["disbursements"]["total"], 1000)  # still committed
		self.assertEqual(s["funds"][0]["paid_out"], 0)
		self.assertEqual(s["funds"][0]["pending"], 1000)

		api.update_item(doc.name, row.doctype, row.name, {"amount": 1200})
		self.claim(doc, self.row(doc))
		s = self.summary()
		self.assertEqual(s["disbursements"]["total"], 1200)
		self.assertEqual(s["funds"][0]["paid_out"], 1200)

		actions = [e.action for e in self.log(row.name)]
		self.assertEqual(actions, ["Line Added", "Claim", "Reverse Claim", "Amount Edit", "Claim"])
		reverse = self.log(row.name)[2]
		self.assertEqual(reverse.reason, REASON)
		self.assertIn("Claimed → Unclaimed", reverse.summary)

	# ------------------------------------------------------------ voids

	def test_void_excludes_line_everywhere_and_is_logged(self):
		doc = self.make_doc(expenses=[
			{"description": "Keep", "amount": 1000, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			{"description": "Drop", "amount": 300, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
		])
		drop = self.row(doc, idx=1)
		with self.assertRaises(frappe.ValidationError):
			api.void_line(doc.name, drop.name, "")
		api.void_line(doc.name, drop.name, "Discontinued — will not be paid")
		doc.reload()
		self.assertEqual(flt(doc.total_amount_disbursed), 1000)
		s = self.summary()
		self.assertEqual(s["disbursements"]["total"], 1000)
		self.assertEqual(s["funds"][0]["pending"], 1000)
		lines = [ln for ln in fin.collect_lines(year=YEAR) if ln.row_name == drop.name]
		self.assertTrue(lines[0].voided and not lines[0].counted)
		self.assertEqual(self.log(drop.name)[-1].action, "Void")
		with self.assertRaises(frappe.ValidationError):
			api.claim_item(doc.name, drop.doctype, drop.name, WORKER, f"{YEAR}-03-15", GEN_CASH)
		api.unvoid_line(doc.name, drop.name, "Event is back on")
		s = self.summary()
		self.assertEqual(s["disbursements"]["total"], 1300)
		self.assertEqual(self.log(drop.name)[-1].action, "Unvoid")

	def test_claimed_line_cannot_be_voided(self):
		doc = self.make_doc()
		row = self.row(doc)
		self.claim(doc, row)
		with self.assertRaises(frappe.ValidationError):
			api.void_line(doc.name, row.name, "Discontinued — will not be paid")

	# ------------------------------------------------------------ audit log

	def test_audit_log_is_append_only(self):
		doc = self.make_doc()
		entry = frappe.get_doc("Disbursement Audit Log", self.log(self.row(doc).name)[0].name)
		entry.reason = "tampered"
		with self.assertRaises(frappe.PermissionError):
			entry.save(ignore_permissions=True)
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("Disbursement Audit Log", entry.name, ignore_permissions=True, force=True)

	def test_period_warning_names_closed_month(self):
		warnings = audit.period_warnings(frappe._dict(month_recorded="March", year_recorded=2026))
		self.assertTrue(any("March 2026" in w for w in warnings))

	# ------------------------------------------------------------ creditors

	def test_creditor_paid_line_payable_and_partial_reimbursement(self):
		doc = self.make_doc()
		row = self.row(doc)
		self.claim(doc, row, received_by=None, received_date=None, paid_by="Creditor", creditor=CREDITOR,
				   creditor_paid_date=f"{YEAR}-03-10", creditor_reference="OR-1")
		row = self.row(doc)
		self.assertTrue(row.payable)
		p = frappe.get_doc("Creditor Payable", row.payable)
		self.assertEqual((p.status, flt(p.outstanding_amount), p.fund), ("Unpaid", 1000, "General"))

		# Expense counts, no church cash moves
		s = self.summary()
		gen = s["funds"][0]
		self.assertEqual(s["disbursements"]["total"], 1000)
		self.assertEqual(s["by_purpose"]["Rent"], 1000)
		self.assertEqual((gen["paid_out"], gen["owed"]), (0, 1000))
		self.assertEqual(cred.reimbursed_by_account(FROM, TO), {})
		owe = cred.who_we_owe(f"{YEAR}-03-31", CREDITOR)
		self.assertEqual(owe["total"], 1000)
		self.assertEqual(owe["creditors"][0]["items"][0]["age_days"], 21)

		# Partial reimbursement: payable and cash account move by the same amount
		r = fapi.create_reimbursement(CREDITOR, f"{YEAR}-03-20", GEN_CASH, "School cashier",
									  [{"payable": p.name, "amount": 400}], "RCPT-9")
		p.reload()
		self.assertEqual((p.status, flt(p.paid_amount), flt(p.outstanding_amount)), ("Partly Paid", 400, 600))
		self.assertEqual(flt(cred.reimbursed_by_account(FROM, TO).get(GEN_CASH)), 400)
		gen = self.summary()["funds"][0]
		self.assertEqual((gen["paid_out"], gen["owed"], gen["disbursements"]), (400, 600, 1000))
		self.assertEqual(gen["after_pending_and_payables"], gen["balance"])  # cash − pending − owed = committed balance
		self.assertEqual(cred.who_we_owe(f"{YEAR}-03-31", CREDITOR)["total"], 600)
		hist = cred.creditor_history(CREDITOR)
		self.assertEqual([x["balance"] for x in hist["rows"]][-2:], [1000, 600])

		# A reimbursed line cannot be reversed or edited until the reimbursement is dealt with
		with self.assertRaises(frappe.ValidationError):
			api.reverse_claim(doc.name, row.name, REASON)
		with self.assertRaises(frappe.ValidationError):
			api.edit_claim(doc.name, row.name, {"amount": 800}, REASON)
		fapi.cancel_reimbursement(r, "Entered against the wrong payable")
		api.reverse_claim(doc.name, row.name, REASON)
		p.reload()
		self.assertEqual(p.docstatus, 2)
		self.assertFalse(self.row(doc).payable)
		actions = [e.action for e in self.log(row.name)]
		for a in ("Claim", "Payable Created", "Reimbursement", "Reimbursement Cancelled", "Reverse Claim", "Payable Cancelled"):
			self.assertIn(a, actions)

	def test_reimbursement_must_use_same_fund(self):
		doc = self.make_doc()
		row = self.row(doc)
		self.claim(doc, row, paid_by="Creditor", creditor=CREDITOR, creditor_paid_date=f"{YEAR}-03-10")
		with self.assertRaises(frappe.ValidationError):
			fapi.create_reimbursement(CREDITOR, f"{YEAR}-03-20", BEN_CASH, "Cashier",
									  [{"payable": self.row(doc).payable, "amount": 100}])

	def test_reimbursement_cannot_exceed_outstanding(self):
		doc = self.make_doc()
		self.claim(doc, self.row(doc), paid_by="Creditor", creditor=CREDITOR, creditor_paid_date=f"{YEAR}-03-10")
		with self.assertRaises(frappe.ValidationError):
			fapi.create_reimbursement(CREDITOR, f"{YEAR}-03-20", GEN_CASH, "Cashier",
									  [{"payable": self.row(doc).payable, "amount": 1500}])

	def test_average_months_stop_at_current_month(self):
		# A year still running averages over the months that happened
		self.assertEqual(fin.average_months("2026-01-01", "2026-12-31", today="2026-11-20"), 11)
		self.assertEqual(fin.average_months("2026-01-01", "2026-11-30", today="2026-11-20"), 11)
		# A finished year, and a range wholly in the future, use all their months
		self.assertEqual(fin.average_months("2025-01-01", "2025-12-31", today="2026-11-20"), 12)
		self.assertEqual(fin.average_months(FROM, TO, today="2026-11-20"), 1)

	def test_averages_rounded_to_centavos(self):
		self.make_doc(expenses=[{"description": "Odd", "amount": 100, "source": GEN_CASH, "purpose": "Rent",
								 "department": "Pasig General"}])
		s = fund_summary.compute(f"{YEAR}-01-01", f"{YEAR}-03-31", with_comments=False)
		gen = s["funds"][0]
		self.assertEqual(s["months"], 3)
		self.assertEqual(gen["avg_disbursements"], 33.33)

	def test_year_end_balance_is_next_years_beginning(self):
		"""The same rule for every fund: what is left at the end of a year, after
		claimed and unclaimed lines, is what the next year starts with."""
		doc = self.make_doc(expenses=[
			{"description": "Claimed", "amount": 1000, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			{"description": "Still pending", "amount": 300, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			{"description": "Dropped", "amount": 50, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			{"description": "Project", "amount": 700, "source": WG_CASH, "department": "Pasig General"},
		])
		self.claim(doc, self.row(doc))
		api.void_line(doc.name, self.row(doc, idx=2).name, "Discontinued — will not be paid")

		year = fund_summary.compute(f"{YEAR}-01-01", f"{YEAR}-12-31", with_comments=False)
		following = fund_summary.compute(f"{YEAR + 1}-01-01", f"{YEAR + 1}-12-31", with_comments=False)
		for now, nxt in zip(year["funds"], following["funds"]):
			self.assertEqual(now["balance"], nxt["beginning"])
			self.assertEqual(now["balance"], round(now["beginning"] + now["collections"] - now["disbursements"], 2))
			self.assertEqual(now["after_pending_and_payables"], now["balance"])
			self.assertEqual(nxt["after_pending_and_payables"], nxt["balance"])
		gen, wg = year["funds"][0], year["funds"][3]
		self.assertEqual((gen["disbursements"], wg["disbursements"]), (1300, 700))
		self.assertEqual(following["funds"][0]["pending_before"] - gen["pending_before"], 300)
		split = following["beginning"]["white_gift"]
		self.assertEqual(split["collected"] + split["left_from_earlier"], wg["balance"])

		# Starting mid-year: March's own lines are in the range, never before it
		self.assertEqual(self.summary()["funds"][0]["beginning"], gen["beginning"])
		april = fund_summary.compute(f"{YEAR}-04-01", f"{YEAR}-04-30", with_comments=False)
		self.assertEqual(april["funds"][0]["beginning"], gen["beginning"] - 1300)

	# ------------------------------------------------------------ year opening

	def open_year(self, year, confirm=True, **amounts):
		"""Declare {fund: (cash, cashless)}; funds left out follow the books."""
		books = yo.books(year)
		funds = []
		for f in fin.FUNDS:
			cash, cashless = amounts.get(f.replace(" ", "_"), (books[f]["cash"], books[f]["cashless"]))
			funds.append({"fund": f, "cash": cash, "cashless": cashless, "reason": "Declared by finance"})
		yapi.save(year, funds)
		return yapi.confirm(year) if confirm else yapi.get(year)

	def year(self, year=YEAR):
		return {f["fund"]: f for f in fund_summary.compute(f"{year}-01-01", f"{year}-12-31", with_comments=False)["funds"]}

	def in_year(self, year=YEAR):
		"""The Year Opening page offers years up to the current one."""
		return patch("church_management.api.year_opening.nowdate", return_value=f"{year}-03-20")

	def test_confirmed_opening_is_the_beginning_balance(self):
		before = self.year()
		collected = sum(yo.white_gift_collected(YEAR - 1).values())
		with self.in_year():
			self.open_year(YEAR, confirm=False, General=(20000, 0))
			self.assertEqual(self.year()["General"]["beginning"], before["General"]["beginning"])  # a draft changes nothing
			self.open_year(YEAR, General=(20000, 0), White_Gift=(30000, 0))
		now = self.year()
		self.assertEqual(now["General"]["beginning"], 20000)
		self.assertEqual(now["White Gift"]["beginning"], 30000 + collected)
		self.assertEqual(now["Mission"]["beginning"], before["Mission"]["beginning"])
		for f in now.values():
			self.assertEqual(f["after_pending_and_payables"], f["balance"])
		self.assertEqual(yo.beginning_by_channel(YEAR)["General"], {"cash": 20000, "cashless": 0})
		# Next year carries the declared amounts on, by the books page too
		self.assertEqual(self.year(YEAR + 1)["General"]["beginning"], now["General"]["balance"])
		for f, by in yo.books(YEAR + 1).items():
			left = self.year(YEAR + 1)[f]["beginning"] - (sum(yo.white_gift_collected(YEAR).values()) if f == "White Gift" else 0)
			self.assertAlmostEqual(sum(by.values()), left, 2)
		# A range across the new year shows the declared difference on its own row
		both = fund_summary.compute(f"{YEAR - 1}-01-01", f"{YEAR}-12-31", with_comments=False)["funds"][0]
		self.assertEqual(both["balance"], now["General"]["balance"])
		self.assertEqual(both["adjustment"], flt(20000 - before["General"]["beginning"], 2))
		# The White Gift projects page uses the same carried-over amount
		pos = white_gift.position(YEAR)
		self.assertEqual((pos["opening_balance"], pos["carried_over"], pos["from_year_opening"]), (30000, 0, True))

	def test_opening_stays_when_last_year_changes(self):
		with self.in_year(YEAR + 1):
			self.open_year(YEAR + 1, General=(5000, 100))
			self.make_doc()  # ₱1,000 of General in the year before
			self.assertEqual(self.year(YEAR + 1)["General"]["beginning"], 5100)
			row = yapi.get(YEAR + 1)["funds"][0]
			self.assertEqual(flt(row["books"] - row["books_when_confirmed"], 2), -1000)

	def test_opening_rules_and_log(self):
		with self.in_year():
			books = yo.books(YEAR)
			funds = [{"fund": f, "cash": 10 + sum(books[f].values()), "cashless": 0} for f in fin.FUNDS]
			yapi.save(YEAR, funds)
			with self.assertRaises(frappe.ValidationError):
				yapi.confirm(YEAR)  # ₱10 off the books and no reason
			for f in funds:
				f["cash"] -= 9.5
			yapi.save(YEAR, funds, general_cash_counted=funds[0]["cash"] + 25000, gcash_counted=40000.5)
			out = yapi.confirm(YEAR)  # centavos need none
			doc = frappe.get_doc("Year Opening", f"YO-{YEAR}")
			self.assertEqual((flt(doc.cash_discrepancy, 2), doc.gcash_discrepancy), (25000, 40000.5))
			self.assertEqual(out["status"], "Confirmed")
			for change in (lambda: yapi.save(YEAR, funds), lambda: yapi.confirm(YEAR), lambda: yapi.reopen(YEAR, ""),
						   lambda: doc.save(), lambda: frappe.delete_doc("Year Opening", doc.name, force=True)):
				with self.assertRaises(frappe.ValidationError):
					change()
			out = yapi.reopen(YEAR, REASON)
			self.assertEqual(out["status"], "Draft")
			self.assertEqual([h["action"] for h in out["history"]], ["Opening Reopened", "Opening Confirmed"])

	def test_claim_over_the_fund_needs_a_reason(self):
		doc = self.make_doc()
		row = self.row(doc)
		with patch.object(yo, "latest", return_value=None):
			self.assertIsNone(api.get_fund_money(doc.name))  # off until an opening is confirmed
		with self.in_year():
			self.open_year(YEAR, General=(600, 0))
		gen = api.get_fund_money(doc.name)["funds"][0]
		self.assertEqual((gen["in_fund"], gen["promised"], gen["left"]), (600, 1000, -400))
		with self.assertRaises(frappe.ValidationError):
			self.claim(doc, row)
		with self.assertRaises(frappe.ValidationError):
			api.claim_items_bulk(doc.name, [row.name], WORKER, f"{YEAR}-03-15", GEN_CASH)
		self.claim(doc, self.row(doc), over_reason="Sunday collection not entered yet")
		entry = self.log(row.name)[-1]
		self.assertEqual(entry.action, "Claim")
		self.assertIn("₱400.00 more than the General fund held: Sunday", entry.reason)

		# A creditor's money is not the fund's: no warning
		doc.reload()
		doc.append("monthly_expense_items", {"description": "By the school", "amount": 9000, "source": GEN_CASH,
											 "purpose": "Rent", "department": "Pasig General"})
		doc.save()
		self.claim(doc, self.row(doc, idx=1), paid_by="Creditor", creditor=CREDITOR, creditor_paid_date=f"{YEAR}-03-10")

	# ------------------------------------------------------------ cash and cashless

	def check_channels(self, fs):
		for f in fs["funds"]:
			by = f["by_channel"]
			for k in by["cash"]:
				self.assertAlmostEqual(by["cash"][k] + by["cashless"][k], f[k], 2, f"{f['fund']} {k}")
			for p in by.values():
				self.assertAlmostEqual(p["after_pending_and_payables"], p["balance"], 2)
		return {f["fund"]: f["by_channel"] for f in fs["funds"]}

	def test_fund_summary_splits_cash_and_cashless(self):
		whole = lambda y: fund_summary.compute(f"{y}-01-01", f"{y}-12-31", with_comments=False)
		with self.in_year():
			self.open_year(YEAR, General=(20000, 500))
		doc = self.make_doc(expenses=[
			{"description": "From cash", "amount": 1000, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			{"description": "From GCash", "amount": 300, "source": GEN_CASHLESS, "purpose": "Rent", "department": "Pasig General"},
			{"description": "School paid", "amount": 200, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
		])
		self.claim(doc, self.row(doc))
		self.claim(doc, self.row(doc, idx=2), paid_by="Creditor", creditor=CREDITOR, creditor_paid_date=f"{YEAR}-03-10")
		gen = self.check_channels(whole(YEAR))["General"]
		self.assertEqual([(gen[c]["beginning"], gen[c]["disbursements"], gen[c]["balance"]) for c in ("cash", "cashless")],
						 [(20000, 1200, 18800), (500, 300, 200)])

		# Repaid through GCash: that part leaves the GCash, not the cash
		fapi.create_reimbursement(CREDITOR, f"{YEAR}-04-05", GEN_CASHLESS, "Cashier", [{"payable": self.row(doc, idx=2).payable, "amount": 150}])
		gen = self.check_channels(whole(YEAR))["General"]
		self.assertEqual((gen["cash"]["balance"], gen["cashless"]["balance"]), (18950, 50))
		nxt = self.check_channels(whole(YEAR + 1))["General"]
		self.assertEqual((nxt["cash"]["beginning"], nxt["cashless"]["beginning"]), (18950, 50))
		self.assertEqual(yo.books(YEAR + 1)["General"], {"cash": 18950, "cashless": 50})
		self.check_channels(whole(2026))
		self.check_channels(fund_summary.compute("2026-05-01", f"{YEAR}-03-31", with_comments=False))

	# ------------------------------------------------------------ money held aside

	def count_year(self):
		"""₱45,000 counted, ₱20,000 of it declared."""
		books = yo.books(YEAR)
		funds = [{"fund": f, "cash": sum(books[f].values()), "cashless": 0, "reason": "Declared by finance"} for f in fin.FUNDS]
		funds[0]["cash"] = 20000
		yapi.save(YEAR, funds, general_cash_counted=45000, gcash_counted=40000.5)
		yapi.confirm(YEAR)
		for target in ("held_money", "doctype.held_money_entry.held_money_entry"):
			p = patch(f"church_management.church_management.{target}.nowdate", return_value=f"{YEAR}-03-20")
			p.start()
			self.addCleanup(p.stop)

	def test_held_money_follows_the_counted_cash(self):
		with self.in_year():
			self.count_year()
		cash = held_money.position("Cash")
		self.assertEqual((cash["counted"], cash["declared_at_start"], cash["held"], cash["expected"]), (45000, 20000, 25000, 45000))
		before = self.year()["General"]["balance"]

		# Other payments and found money move only what is held
		out = hapi.add_entry("Cash", "Out", f"{YEAR}-02-10", 943, "Paid to the school for water", "Cashier")
		hapi.add_entry("Cash", "In", f"{YEAR}-02-11", 100, "Found in the drawer")
		cash = held_money.position("Cash")
		self.assertEqual((cash["held"], cash["expected"]), (24157, 44157))
		self.assertEqual([m["balance"] for m in cash["moves"]], [24057, 24157])
		self.assertEqual(self.year()["General"]["balance"], before)
		for bad in (dict(amount=99999), dict(amount=0), dict(posting_date=f"{YEAR - 1}-12-31"), dict(posting_date=f"{YEAR}-03-21"), dict(description="x")):
			args = dict(channel="Cash", direction="Out", posting_date=f"{YEAR}-02-10", amount=1, description="Long enough")
			with self.assertRaises(frappe.ValidationError):
				hapi.add_entry(**{**args, **bad})
		entry = next(m["document"] for m in out["boxes"][0]["moves"])
		with self.assertRaises(frappe.ValidationError):
			hapi.cancel_entry(entry, "")
		hapi.cancel_entry(entry, REASON)
		self.assertEqual(held_money.position("Cash")["held"], 25100)
		self.assertEqual(frappe.get_all("Disbursement Audit Log", filters={"reference_name": entry}, pluck="action", order_by="creation"),
						 ["Held Money Out", "Held Money Cancelled"])

		# A claim from the declared cash moves the box, not what is held
		doc = self.make_doc()
		self.claim(doc, self.row(doc))
		cash = held_money.position("Cash")
		self.assertEqual((cash["held"], cash["expected"]), (25100, 44100))

	def test_old_debt_is_repaid_from_held_money(self):
		with self.in_year():
			self.count_year()
		before = self.year()["General"]
		old = fapi.create_direct_payable(CREDITOR, f"{YEAR - 1}-06-05", 5000, "General", "Maintenance", "Pasig General", "Electric bill paid by school")
		new = fapi.create_direct_payable(CREDITOR, f"{YEAR}-02-05", 700, "General", "Maintenance", "Pasig General", "Aircon paid by school")
		self.assertEqual(list(yo.late_payables(YEAR)), [old])
		now = self.year()["General"]
		self.assertEqual((now["beginning"], now["balance"], now["owed"]), (20000, before["balance"] - 700, 700))
		self.assertEqual(now["after_pending_and_payables"], now["balance"])
		owe = {i["name"]: i["from_held"] for i in cred.who_we_owe(f"{YEAR}-03-20", CREDITOR)["creditors"][0]["items"]}
		self.assertEqual(owe, {old: True, new: False})

		pay = lambda payable, amount, **kw: fapi.create_reimbursement(CREDITOR, f"{YEAR}-03-10", received_by="Cashier",
																	   allocations=[{"payable": payable, "amount": amount}], **kw)
		with self.assertRaises(frappe.ValidationError):
			pay(old, 5000, source_account=GEN_CASH)  # no fund set this money aside
		with self.assertRaises(frappe.ValidationError):
			pay(new, 700, from_held="Cash")  # the fund pays its own
		pay(old, 3000, from_held="Cash")
		pay(new, 700, source_account=GEN_CASH)
		cash = held_money.position("Cash")
		self.assertEqual((cash["held"], cash["expected"]), (22000, 41300))
		self.assertEqual(cred.reimbursed_by_account(f"{YEAR}-01-01", f"{YEAR}-12-31"), {GEN_CASH: 700})
		now = self.year()["General"]
		self.assertEqual((now["balance"], now["after_pending_and_payables"]), (before["balance"] - 700,) * 2)
		self.assertEqual(cred.who_we_owe(f"{YEAR}-03-20", CREDITOR)["total"], 2000)

	# ------------------------------------------------------------ finance report

	def test_finance_report_matches_the_fund_summary(self):
		self.make_doc(expenses=[
			{"description": "Test Rent", "amount": 1000, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			{"description": "Project", "amount": 300, "source": WG_CASH, "purpose": "White Gift Project", "department": "Pasig General"},
		])
		for year in (2026, YEAR):
			out = finance_report.compute([year])["data"][0]
			s = fund_summary.compute(f"{year}-01-01", f"{year}-12-31", with_comments=False)
			wg = s["disbursements"]["by_fund"]["White Gift"]
			self.assertAlmostEqual(sum(m["disbursements"] for m in out["months"]), s["disbursements"]["total"] - wg, 2)
			self.assertAlmostEqual(sum(m["white_gift_spent"] for m in out["months"]), wg, 2)
			self.assertAlmostEqual(sum(m["collections"] for m in out["months"]),
								   s["collections"]["total"] - s["collections"]["by_fund"]["White Gift"], 2)

	def test_finance_report_marks_unfinished_months(self):
		cover = finance_report._coverage
		self.assertEqual(cover(2025, 10, {"by": {}}, 2)["state"], "part")  # 2 of 4 weeks
		self.assertEqual(cover(2025, 9, {"by": {}}, 4)["state"], "full")
		self.assertEqual(cover(2025, 11, None, 0)["state"], "none")
		with patch("church_management.church_management.finance_report.nowdate", return_value="2099-03-20"):
			self.assertTrue(cover(YEAR, 3, {"by": {}}, None)["running"])
			self.assertEqual(cover(YEAR, 4, {"by": {}}, None)["state"], "none")
			self.assertEqual(cover(YEAR, 2, {"by": {}}, None)["state"], "full")

	def test_direct_payable_counts_as_expense(self):
		name = fapi.create_direct_payable(CREDITOR, f"{YEAR}-03-05", 250, "General", "Maintenance", "Pasig General",
										  "Aircon cleaning paid by school")
		s = self.summary()
		self.assertEqual(s["disbursements"]["total"], 250)
		self.assertEqual(s["funds"][0]["owed"], 250)
		self.assertEqual(s["funds"][0]["paid_out"], 0)
		self.assertEqual(cred.owed_by_fund(f"{YEAR}-03-31", [name]), {"General": 250})
		self.assertEqual(self.log(name)[-1].action, "Payable Created")

	def test_whole_years_use_the_printed_report_then_the_system(self):
		def add(**kw):
			return frappe.get_doc({"doctype": "Printed Finance Report", "collected": 900, "white_gift": 100, "spent": 950,
								   "source": "Test report", **kw}).insert()

		with patch("church_management.api.printed_reports.nowdate", return_value="2027-06-01"):
			self.assertNotIn(2027, [r["year"] for r in papi.get()])  # still running
			system = next(r for r in papi.get() if r["year"] == 2026)
			s = fund_summary.compute("2026-01-01", "2026-12-31", with_comments=False)
			self.assertIsNone(system["source"])
			self.assertAlmostEqual(system["collected"], s["collections"]["total"], 2)
			self.assertAlmostEqual(system["spent"], s["disbursements"]["total"], 2)
			add(year=1999)
			add(year=2026)
			rows = papi.get()
		self.assertEqual(rows[0]["year"], 1999)
		self.assertEqual(rows[0]["left"], -50)
		self.assertEqual([(r["collected"], r["source"]) for r in rows if r["year"] == 2026], [(900, "Test report")])
		self.assertRaises(frappe.ValidationError, add, year=1998, white_gift=901)
		self.assertRaises(frappe.ValidationError, add, year=1998, spent=0)
		frappe.set_user("Guest")
		self.assertRaises(frappe.PermissionError, papi.get)

	# ---------------------------------------------------------- finance insights

	def test_insights_add_up_to_the_other_reports(self):
		with patch("church_management.church_management.finance_insights.nowdate", return_value="2027-01-15"):
			out = finance_insights.compute()
		s = fund_summary.compute("2026-01-01", "2026-12-31", with_comments=False)
		self.assertEqual((out["year"], out["whole"]), (2026, True))  # January 2027 is not finished
		t, c, d = out["totals"], s["collections"], s["disbursements"]
		self.assertAlmostEqual(t["received"], c["total"] - c["by_fund"]["White Gift"], 2)
		self.assertAlmostEqual(t["left"] + t["new_gift"], s["balance"]["total"], 2)
		self.assertAlmostEqual(sum(out["spent_by"].values()), d["total"], 2)
		# What flows into each fund flows out of it
		for f in fin.FUNDS:
			into = sum(v for _a, b, v in out["flow"] if b == f"fund:{f}")
			self.assertAlmostEqual(into, sum(v for a, _b, v in out["flow"] if a == f"fund:{f}"), 2, f)
		tones = [finance_insights.TONES.index(i["tone"]) for i in out["insights"]]
		self.assertEqual(tones, sorted(tones))
		self.assertTrue(all(i["source"] and i["text"] for i in out["insights"]))

	def test_insights_follow_the_year_so_far(self):
		"""In April the year covers January to March, against the same months."""
		with patch("church_management.church_management.finance_insights.nowdate", return_value="2026-04-10"):
			self.assertEqual(finance_insights.years(), [2026])
			out = finance_insights.compute(2026)
		s = fund_summary.compute("2026-01-01", "2026-03-31", with_comments=False)
		self.assertEqual((out["until"], out["whole"], out["plan"], out["chain"]), ("March", False, None, None))
		self.assertAlmostEqual(sum(out["spent_by"].values()), s["disbursements"]["total"], 2)
		giving = next(i for i in out["insights"] if i["key"] == "giving")
		self.assertIn("same months of 2025", giving["text"])
		with patch("church_management.church_management.finance_insights.nowdate", return_value="2026-01-20"):
			self.assertEqual(finance_insights.compute(), {"years": [], "year": None})

	def test_insight_rules(self):
		r = finance_insights.correlation
		line = [(i, i * 2) for i in range(1, 8)]
		self.assertAlmostEqual(r(line), 1)
		self.assertAlmostEqual(r([(x, -y) for x, y in line]), -1)
		self.assertIsNone(r(line[:5]))
		self.assertIsNone(r([(1, y) for _x, y in line]))  # one side never changes
		self.assertEqual(finance_insights.peso(-1234.6), "−₱1,235")
		self.assertEqual(finance_insights._and(["A", "B", "C"]), "A, B and C")
		self.assertEqual([finance_insights.last_month(y, "2027-03-05") for y in (2026, 2027, 2028)], [12, 2, 0])

	def test_checklist_finds_what_is_missing(self):
		def state():
			return {c["key"]: c for c in finance_insights.checks(YEAR, f"{YEAR}-04-02")}

		before = state()
		self.assertFalse(before["sundays"]["ok"])
		self.assertIn("January, February and March", before["disbursements"]["detail"])
		self.make_doc(expenses=[
			{"description": "Test Rent", "amount": 1000, "source": GEN_CASH, "purpose": "Rent", "department": "Pasig General"},
			{"description": "No purpose", "amount": 50, "source": GEN_CASH, "department": "Pasig General"},
		])
		now = state()
		self.assertIn("January and February.", now["disbursements"]["detail"])
		self.assertIn("₱1,050", now["unclaimed"]["detail"])
		self.assertIn("1 item, ₱50", now["purposes"]["detail"])
		self.assertFalse(now["opening"]["ok"])
		for c in now.values():
			self.assertTrue(frappe.db.exists("DocType", c["doctype"]), c["doctype"])

	def test_printed_report_lines_are_compared(self):
		doc = frappe.get_doc({"doctype": "Printed Finance Report", "year": 1998, "collected": 1000, "white_gift": 200, "spent": 900, "source": "Test",
							  "lines": [{"section": "Collection", "item": "Tithes", "amount": 700}, {"section": "Collection", "item": "White Gift", "amount": 200},
										{"section": "Collection", "item": "Misc. Collection", "amount": 100}, {"section": "Expense", "item": "White Gift", "amount": 150},
										{"section": "Expense", "item": "Rent", "amount": 750}]}).insert()
		p = finance_insights.printed_reports()
		self.assertEqual((p[1998].services, p[1998].exp["White Gift"]), (700, 150))
		self.assertEqual(finance_insights._spent(1998, list(range(1, 13)), {}, p), (750, "printed"))
		self.assertEqual(finance_insights._spent(1998, [1, 2], {}, p), (None, None))  # a printed report has no months
		row = next(r for r in finance_insights.agreement({}, p) if r["year"] == 1998)
		self.assertEqual((row["services_printed"], row["services"], row["spent_printed"]), (700, None, 900))
		frappe.local.message_log = []
		doc.lines[0].amount = 650
		doc.save()
		self.assertIn("950", str(frappe.local.message_log))  # said, not refused

	# ------------------------------------------------------------- past years

	def printed(self, year, collected, white_gift, spent, on_hand=0, final=1, coll=(), exp=()):
		return frappe.get_doc({"doctype": "Printed Finance Report", "year": year, "collected": collected, "white_gift": white_gift, "spent": spent, "source": "Test",
							   "money_on_hand": on_hand, "breakdown_final": final,
							   "lines": [{"section": s, "item": i, "amount": a} for s, rows in (("Collection", coll), ("Expense", exp)) for i, a in rows]}).insert()

	def test_past_year_is_told_from_its_printed_report(self):
		self.printed(1997, 800, 100, 700, on_hand=500)
		self.printed(1998, 1000, 200, 900, on_hand=600, coll=[("Tithes", 700), ("White Gift", 200), ("Mission", 100)],
					 exp=[("Rent", 560), ("White Gift", 150), ("Mission Support", 190)])
		out = finance_past_years.compute("1998")
		t = out["totals"]
		self.assertEqual((t["began"], t["received"], t["spent"], t["left"]), (500, 1000, 900, 600))
		into = sum(v for _a, b, v in out["flow"] if b == "fund:All")
		self.assertEqual((into, sum(v for a, _b, v in out["flow"] if a == "fund:All")), (1500, 1500))
		by = {i["key"]: i for i in out["insights"]}
		self.assertEqual((by["fixed"]["value"], by["mission"]["value"], by["giving"]["value"]), ("₱80 of ₱100", "₱90", "+25%"))
		self.assertIn("It follows from the 1997 report", by["follows"]["text"])
		self.assertNotIn("act", {i["tone"] for i in out["insights"]})  # nothing left to decide

	def test_past_year_says_only_what_it_knows(self):
		self.printed(1997, 800, 100, 850)
		out = finance_past_years.compute(1997)
		self.assertEqual((out["totals"]["began"], out["totals"]["left"], out["flow"], out["spent_by"], out["heat"]), (None, None, [], {}, []))
		self.assertEqual([i["key"] for i in out["insights"]], ["net"])
		self.assertIn("only the yearly totals", out["note"])
		self.assertIsNone(finance_past_years.compute(1996))  # no report
		self.assertIsNone(finance_past_years.compute(2026))  # kept in the books
		# Not printed: what was left is worked out from the year before
		self.printed(1995, 800, 100, 700, on_hand=500)
		self.printed(1996, 1000, 200, 1100, final=0, coll=[("Tithes", 800), ("White Gift", 200)], exp=[("Miscellaneous", 1100)])
		out = finance_past_years.compute(1996)
		self.assertEqual(out["totals"]["left"], 400)
		self.assertIn("worked out from the year before", out["note"])
		self.assertIn("unfinished", {i["key"] for i in out["insights"]})
