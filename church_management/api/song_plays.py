"""How often and how lately each library song was sung, from the worship
setlists. A song counts once per service, on the service's date."""
import frappe
from frappe.utils import getdate

from church_management.api import permissions as perms


@frappe.whitelist()
def get_plays():
	"""{song: {added, times, last, next}}: dates are ISO strings. `next` is the
	first service after today it is planned for. Also the first date with a setlist,
	so the library can say how far back the counts go."""
	perms.require_music_access()
	today = getdate()
	songs = {
		s.name: {"added": str(getdate(s.creation)), "times": 0, "last": None, "next": None}
		for s in frappe.get_all("Song", fields=["name", "creation"])
	}
	rows = frappe.db.sql(
		"""
		select distinct i.song, s.service_date, s.service_time
		from `tabWorship Setlist Item` i
		join `tabWorship Setlist` s on s.name = i.parent and i.parenttype = 'Worship Setlist'
		where ifnull(i.song, '') != '' and s.service_date is not null
		order by s.service_date asc
		""",
		as_dict=True,
	)
	since = None
	for r in rows:
		since = since or str(r.service_date)
		p = songs.get(r.song)
		if not p:
			continue
		if r.service_date <= today:
			p["times"] += 1
			p["last"] = str(r.service_date)
		elif not p["next"]:
			p["next"] = str(r.service_date)
	return {"songs": songs, "since": since}
