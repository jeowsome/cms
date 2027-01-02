"""Give every church member the approved envelope number.

Dry run (changes nothing, prints the plan):
	bench --site jbc-pasig.com execute church_management.church_management.renumber_members.run
For real (take a backup first, with nobody entering collections):
	bench --site jbc-pasig.com execute church_management.church_management.renumber_members.run --kwargs "{'apply': 1}"

- Members on the Envelope Assignment list get their new number.
- Everyone else becomes inactive: 32 -> OLD-32. Records and giving stay.
- People on the list with no record yet, and requests marked Done with a new
  number, get a member record.

Church Member records are named by envelope number, so every collection row,
lineup and other link follows its member. All or nothing: if anyone's giving
would come out different, everything is undone. Each change is written to the
member log as "New envelope numbers".
"""
import re

import frappe
from frappe.model.rename_doc import rename_doc

from church_management.church_management import member_log

SOURCE = "New envelope numbers"
GIVING = ("Tithes Collection", "Offering Collection", "Mission Collection")


def build_plan():
	"""(moves {old: new}, new member records, problems that must stop the run)"""
	members = {m.name: m for m in frappe.get_all("Church Member", fields=["name", "envelope_number", "firstname", "lastname", "creation"], limit_page_length=0)}
	listed = frappe.get_all("Envelope Assignment", fields=["name", "number", "first_name", "last_name", "member", "creation"], order_by="number asc", limit_page_length=0)
	moves, new, problems = {}, [], []
	if not listed:
		problems.append("The Envelope Assignment list is empty.")
	for a in listed:
		if a.member in members:
			moves[a.member] = str(a.number)
		else:
			new.append({"envelope_number": str(a.number), "firstname": a.first_name, "lastname": a.last_name, "assignment": a.name})
	numbers = {a.number for a in listed}
	for r in frappe.get_all("Envelope Request", filters={"status": "Done"}, fields=["first_name", "last_name", "gender", "birthday", "member_since", "number_given"], limit_page_length=0):
		if r.number_given not in numbers:
			new.append({"envelope_number": str(r.number_given), "firstname": r.first_name, "lastname": r.last_name,
				"gender": r.gender, "birthday": r.birthday, "member_since": r.member_since})
	loaded = min([a.creation for a in listed], default=None)
	for m in members.values():
		if m.name in moves or m.name.startswith("MT-"):
			continue
		if m.name.startswith("OLD-"):
			problems.append(f"{m.name} is already retired: was this run before?")
		elif loaded and m.creation > loaded:
			problems.append(f"No. {m.name} ({member_log.full_name(m)}) was added after the list was approved. Put them on the list first.")
		else:
			moves[m.name] = f"OLD-{m.name}"
	for m in members.values():
		if m.name != m.envelope_number:
			problems.append(f"Record {m.name} holds envelope number {m.envelope_number}.")
	final = list(moves.values()) + [n["envelope_number"] for n in new]
	problems += [f"No. {n} would go to two people." for n in sorted({n for n in final if final.count(n) > 1})]
	if frappe.db.exists("Version", {"ref_doctype": "Collection", "data": ["like", '%"correction": {"status": "open"%']}):
		problems.append("A collection is being corrected. Finish it first.")
	return moves, new, problems


def giving():
	"""{permanent member ID: (rows, total)} for each kind of giving."""
	out = {}
	for dt in GIVING:
		for rid, rows, total in frappe.db.sql(
			f"select m.record_id, count(*), sum(t.amount) from `tab{dt}` t left join `tabChurch Member` m on m.name = t.number group by m.record_id"
		):
			out[(dt, rid)] = (rows, total)
	return out


def rename_all(moves):
	"""Rename so nobody ever lands on a number still in use; a circle
	(1 -> 8 -> 1) is opened with one temporary name."""
	left = {old: new for old, new in moves.items() if old != new}
	while left:
		ready = [old for old, new in left.items() if new not in left]
		if not ready:
			old, new = next(iter(left.items()))
			_rename(old, f"TMP-{old}")
			del left[old]
			left[f"TMP-{old}"] = new
			continue
		for old in ready:
			_rename(old, left.pop(old))


def _rename(old, new):
	rename_doc("Church Member", old, new, force=True, show_alert=False, rebuild_search=False)


def run(apply=0):
	moves, new, problems = build_plan()
	changed = {o: n for o, n in moves.items() if o != n}
	retired = [n for n in changed.values() if n.startswith("OLD-")]
	print(f"{len(changed) - len(retired)} get a new number, {len(moves) - len(changed)} keep theirs, {len(retired)} become OLD-, {len(new)} new member records")
	for p in problems:
		print("STOP:", p)
	if problems:
		return
	if not int(apply):
		print("\n".join(f"  {o} -> {n}" for o, n in sorted(changed.items(), key=lambda c: (int(re.search(r'\d+', c[0]).group()), c[0]))))
		print("Dry run: nothing was changed.")
		return

	before = giving()
	ids = dict(frappe.get_all("Church Member", fields=["name", "record_id"], as_list=True, limit_page_length=0))
	try:
		with member_log.through(SOURCE):
			# 1. the numbers (this writes the log), 2. the records' names
			for old, number in changed.items():
				doc = frappe.get_doc("Church Member", old)
				doc.envelope_number = number
				doc.save(ignore_permissions=True)
			for r in frappe.get_all("Music Team Registration", fields=["name", "envelope_number", "matched_church_member"], limit_page_length=0):
				if r.envelope_number and r.envelope_number == r.matched_church_member and r.envelope_number in changed:
					frappe.db.set_value("Music Team Registration", r.name, "envelope_number", changed[r.envelope_number], update_modified=False)
			rename_all(moves)
			for n in new:
				assignment = n.pop("assignment", None)
				doc = frappe.get_doc({"doctype": "Church Member", **n}).insert(ignore_permissions=True)
				if assignment:
					frappe.db.set_value("Envelope Assignment", assignment, "member", doc.name)
		check(moves, ids, before, new)
	except Exception:
		frappe.db.rollback()
		frappe.clear_cache()
		print("Something did not match: everything was undone.")
		raise
	frappe.db.commit()
	frappe.enqueue("frappe.utils.global_search.rebuild_for_doctype", doctype="Church Member")
	print("Done. Everyone's giving is the same as before.")


def check(moves, ids, before, new):
	now = {m.record_id: m for m in frappe.get_all("Church Member", fields=["name", "envelope_number", "record_id"], limit_page_length=0)}
	if len(now) != len(ids) + len(new):
		frappe.throw("The number of members is not what it should be.")
	for old, number in moves.items():
		m = now[ids[old]]
		if (m.name, m.envelope_number) != (number, number):
			frappe.throw(f"No. {old} should be {number} but is {m.name}.")
	if giving() != before:
		frappe.throw("Someone's giving is not the same as before.")
