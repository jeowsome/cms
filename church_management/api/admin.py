"""Admin endpoints for assigning church-management roles to Frappe Users via the SPA."""
import json

import frappe

from church_management.api import permissions as perms


# Roles the SPA is allowed to grant or revoke. Anything else on a User
# document (Frappe built-ins, ERPNext modules, etc.) is left untouched.
# Music Team Leader and Worship Leader are not here: the Administrator grants
# them to music team members in Music Team → Role assignments.
MANAGED_ROLES = (
	"Finance Team",
	"Music Team Member",
	"Donation Editor",
	"Pastor",
)
# Subsets a non-admin operator may manage. Admin can manage all MANAGED_ROLES.
# Worship Leader and Music Team Leader are granted by the Administrator only
# (Music Team → Role assignments).
LEADER_GRANTABLE = ("Music Team Member",)
DONATION_ADMIN_GRANTABLE = ("Donation Editor",)


def _grantable():
	if perms.is_admin():
		return set(MANAGED_ROLES)
	grantable = set()
	if perms.is_music_leader():
		grantable |= set(LEADER_GRANTABLE)
	if perms.is_donation_admin():
		grantable |= set(DONATION_ADMIN_GRANTABLE)
	return grantable


def _require_role_admin():
	if not (perms.is_admin() or perms.is_music_leader() or perms.is_donation_admin()):
		frappe.throw(
			"Music Team Leader, Pasig Admin or Administrator access required.",
			frappe.PermissionError,
		)


@frappe.whitelist()
def list_grantable_roles():
	"""Roles the current user is allowed to grant/revoke."""
	_require_role_admin()
	return sorted(_grantable())


@frappe.whitelist()
def list_assignable_users(search=None):
	"""Return non-Guest users with their managed-role assignments and any linked
	Church Member. Music Team Leader sees Website Users only; Admin sees every
	enabled user."""
	_require_role_admin()

	# Base filter — always exclude Guest and Administrator.
	filters = [
		["enabled", "=", 1],
		["name", "not in", ["Guest", "Administrator"]],
	]
	# Non-admins should only see Website Users (typical music team accounts) so
	# they don't accidentally edit staff/system accounts.
	if not perms.is_admin():
		filters.append(["user_type", "=", "Website User"])
	if search:
		# Frappe `or_filters` would be nicer; for simplicity just match full_name.
		filters.append(["full_name", "like", f"%{search}%"])

	users = frappe.get_all(
		"User", filters=filters,
		fields=["name", "email", "full_name", "enabled", "user_image", "user_type"],
		order_by="full_name asc",
		limit_page_length=500,
	)

	# The historical department accounts are System Users, so a non-admin
	# donation operator would never see them under the Website User filter.
	# Pull donation-role holders in explicitly.
	if not perms.is_admin() and perms.is_donation_admin():
		donation_holders = frappe.get_all(
			"Has Role",
			filters={"role": ["in", ["Donation Editor", "Donation Creator"]], "parenttype": "User"},
			pluck="parent",
			distinct=True,
		)
		listed = {u.name for u in users}
		extra_filters = [
			["enabled", "=", 1],
			["name", "in", [h for h in donation_holders if h not in listed]],
			["name", "not in", ["Guest", "Administrator"]],
		]
		if search:
			extra_filters.append(["full_name", "like", f"%{search}%"])
		users += frappe.get_all(
			"User", filters=extra_filters,
			fields=["name", "email", "full_name", "enabled", "user_image", "user_type"],
			order_by="full_name asc",
			limit_page_length=500,
		)
		users.sort(key=lambda u: (u.full_name or u.name or "").lower())

	if not users:
		return []

	user_names = [u.name for u in users]
	# Bulk-fetch managed role assignments
	role_rows = frappe.db.sql(
		"""
		SELECT parent, role FROM `tabHas Role`
		WHERE parent IN %(users)s
		  AND role IN %(roles)s
		  AND parenttype = 'User'
		""",
		{"users": tuple(user_names), "roles": tuple(MANAGED_ROLES)},
		as_dict=True,
	)
	by_user = {}
	for r in role_rows:
		by_user.setdefault(r["parent"], []).append(r["role"])

	# Bulk-detect admin-bypass users (System Manager / Administrator). Admins
	# implicitly satisfy every MANAGED_ROLE via permissions.FINANCE_ROLES etc.,
	# so the UI surfaces this so operators don't think the user lacks access.
	admin_rows = frappe.db.sql(
		"""
		SELECT parent FROM `tabHas Role`
		WHERE parent IN %(users)s
		  AND role IN %(admin_roles)s
		  AND parenttype = 'User'
		""",
		{"users": tuple(user_names), "admin_roles": tuple(perms.ADMIN_ROLES)},
		as_dict=True,
	)
	admin_users = {r["parent"] for r in admin_rows}

	# Department donation assignments — shown as context next to the
	# Donations role toggle so operators know what a role-holder can see.
	# A user is on a record either as `assigned_to` or in the `assignees` table.
	dept_rows = frappe.db.sql(
		"""
		select d.assigned_to as user, d.department from `tabDonation` d
		where d.assigned_to in %(users)s
		union
		select a.user as user, d.department from `tabDonation` d
		inner join `tabDonation Assignee` a
			on a.parent = d.name and a.parenttype = 'Donation'
		where a.user in %(users)s
		""",
		{"users": tuple(user_names)},
		as_dict=True,
	)
	depts_by_user = {}
	for r in dept_rows:
		depts_by_user.setdefault(r.user, set()).add(r.department)

	# Linked Church Member by email (so the UI can show who's a real church member)
	member_by_email = {}
	emails = [u.email for u in users if u.email]
	if emails:
		members = frappe.get_all(
			"Church Member",
			filters={"email_address": ["in", emails]},
			fields=["name", "email_address", "firstname", "lastname"],
		)
		for m in members:
			member_by_email[m.email_address] = m

	out = []
	for u in users:
		member = member_by_email.get(u.email)
		out.append({
			"name": u.name,
			"email": u.email,
			"full_name": u.full_name or u.email,
			"user_type": u.user_type,
			"enabled": bool(u.enabled),
			"user_image": u.user_image,
			"roles": sorted(by_user.get(u.name, [])),
			"donation_departments": sorted(depts_by_user.get(u.name, [])),
			"is_admin": u.name in admin_users,
			"church_member": member.name if member else None,
			"church_member_name": (
				((member.firstname or "") + " " + (member.lastname or "")).strip()
				if member else None
			),
		})
	return out


@frappe.whitelist()
def set_user_roles(user, roles):
	"""Set the user's managed-role assignments to exactly `roles` (within the
	caller's grantable set). Roles outside that set are silently ignored.
	Unmanaged roles on the User document are never touched.
	"""
	_require_role_admin()
	if user in ("Administrator", "Guest"):
		frappe.throw("Cannot modify the Administrator or Guest user.", frappe.PermissionError)
	if isinstance(roles, str):
		roles = json.loads(roles)
	grantable = _grantable()
	target = {r for r in (roles or []) if r in grantable}

	# Reject any attempt to grant an unknown role.
	bad = set(roles or []) - set(MANAGED_ROLES)
	if bad:
		frappe.throw(
			f"These roles are not managed by this app: {', '.join(sorted(bad))}",
			frappe.PermissionError,
		)
	# Reject non-grantable (e.g. music leader trying to grant Finance Team).
	out_of_scope = set(roles or []) - grantable - set()
	if out_of_scope:
		frappe.throw(
			f"You are not allowed to grant: {', '.join(sorted(out_of_scope))}",
			frappe.PermissionError,
		)

	user_doc = frappe.get_doc("User", user)
	current_managed = {r.role for r in (user_doc.roles or []) if r.role in grantable}
	to_remove = current_managed - target
	to_add = target - {r.role for r in (user_doc.roles or [])}

	if to_remove:
		user_doc.roles = [r for r in (user_doc.roles or []) if r.role not in to_remove]
	for r in to_add:
		user_doc.append("roles", {"role": r})

	user_doc.flags.ignore_permissions = True
	user_doc.save()
	frappe.db.commit()
	return {
		"ok": True,
		"user": user,
		"roles": sorted(r.role for r in user_doc.roles if r.role in MANAGED_ROLES),
	}


# ---------------------------------------------------------------------------
# View as another account (Administrator only)
# ---------------------------------------------------------------------------
# Unlike Frappe's built-in impersonation, the person is not sent an alert. The
# switch is still written to the Activity Log, and every change made while
# viewing is recorded with `impersonated_by` in its version history.


def _require_administrator():
	if frappe.session.user != "Administrator":
		frappe.throw("Only the Administrator can view as another account.", frappe.PermissionError)


@frappe.whitelist()
def list_viewable_users(search=None):
	"""Enabled accounts the Administrator can switch to, with a short role summary."""
	_require_administrator()
	filters = [["enabled", "=", 1], ["name", "not in", ["Administrator", "Guest"]]]
	or_filters = None
	if search:
		like = f"%{search.strip()}%"
		or_filters = [["name", "like", like], ["full_name", "like", like]]
	users = frappe.get_all(
		"User", filters=filters, or_filters=or_filters,
		fields=["name", "full_name", "user_type", "last_login", "user_image"],
		order_by="last_login desc", limit_page_length=40,
	)
	names = [u.name for u in users]
	roles = {}
	for r in frappe.get_all("Has Role", filters={"parent": ["in", names or ["-"]], "parenttype": "User"}, fields=["parent", "role"]):
		roles.setdefault(r.parent, []).append(r.role)
	shown = {"Music Team Leader", "Worship Leader", "Music Team Member", "Finance Team", "Pastor", "Donation Editor", "System Manager"}
	members = dict(frappe.get_all("Church Member", filters={"email_address": ["in", names or ["-"]]}, fields=["email_address", "name"], as_list=True))
	for u in users:
		u["roles"] = sorted(set(roles.get(u.name, [])) & shown)
		u["church_member"] = members.get(u.name)
		u["last_login"] = str(u["last_login"]) if u.get("last_login") else None
	return users


@frappe.whitelist()
def view_as(user):
	"""Switch this browser session to `user`, without notifying them."""
	_require_administrator()
	if user in ("Administrator", "Guest") or not frappe.db.get_value("User", user, "enabled"):
		frappe.throw("Pick an enabled account.")
	frappe.get_doc({
		"doctype": "Activity Log",
		"user": user,
		"status": "Success",
		"subject": f"Administrator viewed the app as {user}",
		"operation": "Impersonate",
	}).insert(ignore_permissions=True, ignore_links=True)
	frappe.local.login_manager.impersonate(user)
	return {"ok": True, "user": user}


@frappe.whitelist()
def stop_viewing_as():
	"""Return to the Administrator account from a 'view as' session."""
	if frappe.session.data.get("impersonated_by") != "Administrator":
		frappe.throw("This session isn't a 'view as' session.", frappe.PermissionError)
	from frappe.sessions import delete_session

	old_sid = frappe.session.sid
	frappe.local.login_manager.login_as("Administrator")
	delete_session(old_sid, reason="Stopped viewing as another account")
	return {"ok": True}
