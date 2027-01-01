"""What each musician has put in their phone calendar from My Schedule.

A phone calendar can't be read back, so this keeps the details as they were when
the member tapped Add: {event id: {start, role, place}}. The page compares them
with the schedule and shows a reminder on the card when something changed.
Stored as one user default per login; events that are over drop off.
"""
import json
import re
from datetime import datetime, timezone

import frappe

from church_management.api import permissions as perms

KEY = "music_calendar_events"
# Made by frontend/src/utils/phoneCalendar.js. A practice without "-evening" is the morning's.
EVENT_ID = re.compile(r"music-(practice-\d{4}-\d{2}-\d{2}(-evening)?|\d{4}-\d{2}-\d{2}-(morning|evening))")
START = "%Y-%m-%dT%H:%M:%SZ"
MAX_EVENTS = 150


def _start(event):
	try:
		return datetime.strptime(event["start"], START).replace(tzinfo=timezone.utc)
	except (KeyError, TypeError, ValueError):
		return None


def merge_events(saved, added=None, removed=None, now=None):
	"""`saved` with events added or replaced, others taken out, and past or malformed ones dropped."""
	now = now or datetime.now(timezone.utc)
	out = {k: v for k, v in {**saved, **(added or {})}.items() if k not in set(removed or [])}
	out = {
		k: {"start": v["start"], "role": str(v.get("role") or "")[:140], "place": str(v.get("place") or "")[:140]}
		for k, v in out.items()
		if EVENT_ID.fullmatch(k) and _start(v) and _start(v) > now
	}
	return dict(sorted(out.items(), key=lambda kv: kv[1]["start"])[:MAX_EVENTS])


def _saved():
	return json.loads(frappe.defaults.get_user_default(KEY, frappe.session.user) or "{}")


@frappe.whitelist()
def get_my_calendar():
	perms.require_music_access()
	return merge_events(_saved())


@frappe.whitelist(methods=["POST"])
def save_my_calendar(added=None, removed=None):
	"""Remember events just put in the phone calendar, forget ones taken out of it."""
	perms.require_music_access()
	added, removed = frappe.parse_json(added) or {}, frappe.parse_json(removed) or []
	if not isinstance(added, dict) or not isinstance(removed, list):
		frappe.throw("Calendar events were not in the expected form.")
	events = merge_events(_saved(), added, removed)
	frappe.defaults.set_user_default(KEY, json.dumps(events), frappe.session.user)
	return events
