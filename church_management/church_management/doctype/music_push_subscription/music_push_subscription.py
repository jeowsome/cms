# Copyright (c) 2026, Jeomar Bayoguina and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class MusicPushSubscription(Document):
	"""One browser/device that receives JBC Music Team push notifications.
	Managed from the app (api/music_push.py); expired ones delete themselves."""
