import frappe


def get_context(context):
	"""Public page: type your name, see your new envelope number."""
	context.no_cache = 1
	context.no_sitemap = 1
	context.csrf_token = "" if frappe.session.user == "Guest" else frappe.sessions.get_csrf_token()
