"""Seed the starter Song Tags once. Runs after every migrate but only while
there are no tags at all, so tags the team deletes are not brought back."""
import frappe

DEFAULT_TAGS = [
	("Praise", "amber"),
	("Worship", "rose"),
	("Hymn", "slate"),
	("Opening", "sky"),
	("Closing", "sky"),
	("Offering", "emerald"),
	("Lord's Supper", "violet"),
	("Invitation", "orange"),
	("Prayer", "teal"),
	("Baptism", "sky"),
	("Christmas", "emerald"),
	("Easter", "violet"),
	("Thanksgiving", "amber"),
	("Missions", "orange"),
	("Mother's Day", "rose"),
	("Father's Day", "slate"),
	("Youth", "teal"),
]


def execute():
	if not frappe.db.table_exists("Song Tag") or frappe.db.count("Song Tag"):
		return
	for tag, color in DEFAULT_TAGS:
		frappe.get_doc({"doctype": "Song Tag", "tag_name": tag, "color": color}).insert(ignore_permissions=True)
	frappe.db.commit()
