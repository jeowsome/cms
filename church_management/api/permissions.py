"""Role-based access helpers used by every SPA endpoint.

The SPA serves three audiences from the same Vue app:

  - Finance Team / Administrator → Disbursements
  - Music Team Leader / Worship Leader / Administrator → full Music tooling
  - Music Team Member → slim profile + own schedule + swap requests

Every server-side route that mutates state should call the matching
`require_*` helper before doing anything. Read endpoints typically rely on
`@frappe.whitelist()` (logged-in only) and then filter by role.
"""
import frappe


ADMIN_ROLES = {"System Manager", "Administrator"}
FINANCE_ROLES = {"Finance Team"} | ADMIN_ROLES
DONATION_ROLES = {"Donation Editor", "Donation Creator"} | ADMIN_ROLES

# Users assigned to this department's Donation records see every department.
DONATION_ADMIN_DEPARTMENT = "Pasig Admin"

# Users on this department's Donation records may open the Frappe desk (/app).
DESK_DEPARTMENT = "Pasig General"
MUSIC_LEADER_ROLES = {"Music Team Leader"} | ADMIN_ROLES
WORSHIP_LEADER_ROLES = {"Worship Leader"} | MUSIC_LEADER_ROLES
MUSIC_MEMBER_ROLES = {"Music Team Member"} | WORSHIP_LEADER_ROLES
MUSIC_ANY_ROLES = MUSIC_MEMBER_ROLES  # any music role grants music-area access
PASTOR_ROLES = {"Pastor"} | ADMIN_ROLES


def _roles(user=None):
	user = user or frappe.session.user
	if user == "Guest":
		return set()
	return set(frappe.get_roles(user))


def is_admin(user=None):
	return bool(_roles(user) & ADMIN_ROLES)


def is_finance(user=None):
	return bool(_roles(user) & FINANCE_ROLES)


def is_music_leader(user=None):
	return bool(_roles(user) & MUSIC_LEADER_ROLES)


def is_worship_leader(user=None):
	return bool(_roles(user) & WORSHIP_LEADER_ROLES)


def is_music_member(user=None):
	return bool(_roles(user) & MUSIC_MEMBER_ROLES)


def has_music_access(user=None):
	return bool(_roles(user) & MUSIC_ANY_ROLES)


def has_finance_access(user=None):
	return is_finance(user)


def _user_donations(user, column, extra_where="", extra_args=None):
	"""Distinct `column` values of Donation docs the user is on — either as
	`assigned_to` or via the `assignees` child table."""
	args = {"user": user, **(extra_args or {})}
	return [
		r[0]
		for r in frappe.db.sql(
			f"""
			select distinct d.`{column}`
			from `tabDonation` d
			left join `tabDonation Assignee` a
				on a.parent = d.name and a.parenttype = 'Donation'
			where (d.assigned_to = %(user)s or a.user = %(user)s) {extra_where}
			""",
			args,
		)
	]


def donation_departments(user=None):
	"""Departments a user records donations for — derived from the Donation
	docs they are on. This is the only user↔department mapping."""
	user = user or frappe.session.user
	if user == "Guest":
		return []
	return _user_donations(user, "department")


def donation_record_names(user=None):
	"""Names of the Donation docs the user is on. Visibility is per record:
	an invite grants exactly that record, and removal takes it away."""
	user = user or frappe.session.user
	if user == "Guest":
		return []
	return _user_donations(user, "name")


def has_desk_access(user=None):
	"""Only Administrator / System Manager, or users on a Pasig General
	department Donation record, may open the Frappe desk (/app)."""
	user = user or frappe.session.user
	if user == "Guest":
		return False
	if user == "Administrator" or is_admin(user):
		return True
	return bool(
		_user_donations(
			user,
			"name",
			extra_where="and d.department = %(dept)s",
			extra_args={"dept": DESK_DEPARTMENT},
		)
	)


def is_donation_admin(user=None):
	"""Administrator / System Manager, or a donation-role holder on the
	Pasig Admin department's records — they see donations of every department."""
	user = user or frappe.session.user
	if is_admin(user):
		return True
	return (
		has_donation_access(user)
		and DONATION_ADMIN_DEPARTMENT in donation_departments(user)
	)


def has_donation_access(user=None):
	"""Access to the donation pages is purely role-gated so revoking the role
	on /admin/roles fully revokes access; Donation.assigned_to only scopes
	which departments a role-holder sees."""
	return bool(_roles(user) & DONATION_ROLES)


def require_donation_access():
	if not has_donation_access():
		frappe.throw("Donation access required.", frappe.PermissionError)


def require_donation_admin():
	if not is_donation_admin():
		frappe.throw(
			"Only Pasig Admin or Administrator can perform this action.",
			frappe.PermissionError,
		)


def require_finance():
	if not has_finance_access():
		frappe.throw("Finance Team access required.", frappe.PermissionError)


def require_music_access():
	if not has_music_access():
		frappe.throw("Music Team access required.", frappe.PermissionError)


def require_admin():
	if not is_admin():
		frappe.throw("Only the Administrator can do this.", frappe.PermissionError)


def require_music_leader():
	if not is_music_leader():
		frappe.throw("Only Music Team Leader can perform this action.", frappe.PermissionError)


def require_worship_leader():
	"""Worship Leader can edit songs/practice/lineup; Music Team Leader and Admin
	implicitly satisfy this."""
	if not is_worship_leader():
		frappe.throw("Only Worship Leader can perform this action.", frappe.PermissionError)


LEAD_ROLE = "Worship Lead"


def own_member(user=None):
	"""The Church Member linked to a login (by email), or None. Administrators
	are never on the music team, so they have no member record here."""
	user = user or frappe.session.user
	if user == "Guest" or is_admin(user):
		return None
	return frappe.db.get_value("Church Member", {"email_address": user}, "name")


def admin_users():
	"""Enabled logins that hold an administrator role (kept off the music team)."""
	users = set(frappe.get_all("Has Role", filters={"role": ["in", list(ADMIN_ROLES)], "parenttype": "User"}, pluck="parent"))
	users.add("Administrator")
	return users


def leads_service(sunday_date, service_time=None, user=None):
	"""True when the user's member is assigned as Worship Lead on that date
	(and that service, when given) — they lead that lineup."""
	member = own_member(user)
	if not member or not sunday_date:
		return False
	filters = {"sunday_date": sunday_date, "music_role": LEAD_ROLE, "member": member}
	if service_time:
		filters["service_time"] = "Evening" if str(service_time).lower() in ("pm", "evening") else "Morning"
	return bool(frappe.db.exists("Ministry Schedule Assignment", filters))


def can_lead(sunday_date, service_time=None, user=None):
	"""Music Team Leader / Admin on any service, or the worship leader of this one."""
	return is_music_leader(user) or leads_service(sunday_date, service_time, user)


def require_lead_or_leader(sunday_date, service_time=None):
	if not can_lead(sunday_date, service_time):
		frappe.throw(
			"Only the worship leader of this service or a Music Team Leader can do this.",
			frappe.PermissionError,
		)


def is_pastor(user=None):
	return bool(_roles(user) & PASTOR_ROLES)


def is_planning_admin(user=None):
	"""Plans every department's GPOA entries: Finance Team, the pastor,
	Pasig Admin (donation admins) and Administrator."""
	return has_finance_access(user) or is_pastor(user) or is_donation_admin(user)


def planning_departments(user=None):
	"""Departments a user may plan for, or None for every department.
	Department users are the ones on that department's Donation record."""
	if is_planning_admin(user):
		return None
	if not has_donation_access(user):
		return []
	return donation_departments(user)


def has_planning_access(user=None):
	return is_planning_admin(user) or bool(planning_departments(user))


def require_planning_access():
	if not has_planning_access():
		frappe.throw("GPOA planning access required.", frappe.PermissionError)


def require_planning_admin():
	if not is_planning_admin():
		frappe.throw("Only Finance Team, the pastor or Pasig Admin can do this.", frappe.PermissionError)


def can_edit_calendar(user=None):
	"""Adds, edits and deletes calendar activities, and the regular
	activities that put dates on it: the Administrator only, for now."""
	return is_admin(user)


def require_calendar_editor():
	if not can_edit_calendar():
		frappe.throw(
			"Only the Administrator can add, change or delete calendar activities.", frappe.PermissionError
		)


def require_department(department):
	"""Department users may only change their own departments' entries."""
	allowed = planning_departments()
	if allowed is not None and department not in allowed:
		frappe.throw(f"You can only plan for {', '.join(allowed) or 'your department'}.", frappe.PermissionError)


def require_pastor():
	if not is_pastor():
		frappe.throw("Only the pastor can do this.", frappe.PermissionError)


def role_flags(user=None):
	"""Single dict of every role flag — used by whoami() so the SPA can route
	without re-querying."""
	user = user or frappe.session.user
	if user == "Guest":
		return {
			"is_admin": False,
			"is_finance": False,
			"is_music_leader": False,
			"is_worship_leader": False,
			"is_music_member": False,
			"has_music_access": False,
			"has_finance_access": False,
			"has_donation_access": False,
			"is_donation_admin": False,
			"is_pastor": False,
			"has_planning_access": False,
			"is_planning_admin": False,
		}
	roles = _roles(user)
	return {
		"is_admin": bool(roles & ADMIN_ROLES),
		"is_finance": bool(roles & FINANCE_ROLES),
		"is_music_leader": bool(roles & MUSIC_LEADER_ROLES),
		"is_worship_leader": bool(roles & WORSHIP_LEADER_ROLES),
		"is_music_member": bool(roles & MUSIC_MEMBER_ROLES),
		"has_music_access": bool(roles & MUSIC_ANY_ROLES),
		"has_finance_access": bool(roles & FINANCE_ROLES),
		"has_donation_access": has_donation_access(user),
		"is_donation_admin": is_donation_admin(user),
		"is_pastor": bool(roles & PASTOR_ROLES),
		"has_planning_access": has_planning_access(user),
		"is_planning_admin": is_planning_admin(user),
	}
