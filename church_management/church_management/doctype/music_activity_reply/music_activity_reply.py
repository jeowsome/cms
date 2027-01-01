# Copyright (c) 2027, Jeomar Bayoguina and contributors
# For license information, please see license.txt
"""One musician's Going / Not going for a music team activity on the church
calendar. `for_date` is the date they answered for: when the activity moves,
the answer no longer counts and they are asked again (api/music_lineups.py)."""
from frappe.model.document import Document


class MusicActivityReply(Document):
	pass
