import frappe
from frappe.sessions import get_csrf_token


@frappe.whitelist(allow_guest=True, methods=["GET"])
def csrf_token():
	"""The current session's CSRF token, for pages whose embedded token went stale.

	A page keeps the token it was rendered with; after a login in another tab, a
	session expiry or a restart, every POST from it fails with CSRFTokenError (400).
	The frontend calls this to get the live token and retries once. GET only: Frappe
	checks CSRF on unsafe methods, and a cross-origin page cannot read the response.
	"""
	if frappe.session.user == "Guest":
		return ""
	return get_csrf_token()
