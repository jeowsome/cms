import frappe

from church_management.www.church_management import get_spa_assets


def get_context(context):
	"""Public song / setlist share links: guest-allowed mount of the SPA at
	#/shared/song/<token> or #/shared/setlist/<token>. Only items whose
	sharing is switched on are served (api.songs.get_shared_*)."""
	context.no_cache = 1
	context.show_sidebar = False
	try:
		context.csrf_token = frappe.sessions.get_csrf_token()
	except Exception:
		context.csrf_token = ""
	context.update(get_spa_assets())
