"""Phone/desktop push notifications for the JBC Music Team app (Web Push).

Every Music Team Alert (see music_schedule.alert) is also pushed to the
recipient's subscribed devices, from a background job. Devices subscribe from
the app's profile page; the browser's subscription (endpoint + keys) is kept in
Music Push Subscription. The site's VAPID key pair lives in site_config.json
(music_vapid_private / music_vapid_public), created on first use.
"""
import hashlib
import json
import re
from urllib.parse import urlparse

import frappe
from frappe.utils import cint, now_datetime

from church_management import webpush
from church_management.api import permissions as perms

APP_NAME = "JBC Music Team"
SPA = "/church_management"
MAX_FAILURES = 5

# Only real browser push services: the server POSTs to whatever endpoint a
# device registers, so anything else is refused (no requests to arbitrary URLs).
PUSH_HOSTS = (
	"fcm.googleapis.com", "android.googleapis.com", "updates.push.services.mozilla.com",
	"web.push.apple.com", "notify.windows.com",
)
PUSH_HOST_SUFFIXES = (".push.services.mozilla.com", ".push.apple.com", ".notify.windows.com", ".googleapis.com")


def _vapid():
	conf = frappe.get_site_config()
	if not conf.get("music_vapid_private") or not conf.get("music_vapid_public"):
		from frappe.installer import update_site_config

		private, public = webpush.generate_vapid_keys()
		update_site_config("music_vapid_private", private)
		update_site_config("music_vapid_public", public)
		frappe.local.conf.music_vapid_private, frappe.local.conf.music_vapid_public = private, public
		return private, public
	return conf["music_vapid_private"], conf["music_vapid_public"]


def _hash(endpoint):
	return hashlib.sha256(endpoint.encode()).hexdigest()


def _clean_subscription(subscription):
	if isinstance(subscription, str):
		subscription = json.loads(subscription)
	endpoint = (subscription or {}).get("endpoint") or ""
	keys = (subscription or {}).get("keys") or {}
	url = urlparse(endpoint)
	host = (url.hostname or "").lower()
	if url.scheme != "https" or not (host in PUSH_HOSTS or host.endswith(PUSH_HOST_SUFFIXES)):
		frappe.throw("This browser's push service isn't supported.")
	if not keys.get("p256dh") or not keys.get("auth") or len(endpoint) > 2000:
		frappe.throw("Invalid push subscription.")
	try:
		if len(webpush.b64u_decode(keys["p256dh"])) != 65 or len(webpush.b64u_decode(keys["auth"])) < 16:
			raise ValueError
	except Exception:
		frappe.throw("Invalid push subscription keys.")
	return endpoint, keys["p256dh"], keys["auth"]


def _device_label():
	try:
		ua = frappe.get_request_header("User-Agent") or ""
	except RuntimeError:  # no web request (console, background job)
		ua = ""
	os_ = next((n for k, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"),
	                           ("Windows", "Windows"), ("Mac OS", "Mac"), ("CrOS", "Chromebook"),
	                           ("Linux", "Linux")) if k in ua), "Device")
	br = next((n for k, n in (("Edg/", "Edge"), ("SamsungBrowser", "Samsung Internet"), ("Firefox", "Firefox"),
	                          ("CriOS", "Chrome"), ("Chrome", "Chrome"), ("Safari", "Safari")) if k in ua), "")
	return f"{os_} · {br}" if br else os_


@frappe.whitelist()
def push_config():
	perms.require_music_access()
	_, public = _vapid()
	devices = frappe.get_all(
		"Music Push Subscription", filters={"user": frappe.session.user},
		fields=["name", "device", "endpoint_hash", "last_success", "creation"], order_by="creation desc",
	)
	return {"public_key": public, "devices": devices}


@frappe.whitelist(methods=["POST"])
def push_subscribe(subscription):
	"""Register (or move to this user) a device's push subscription."""
	perms.require_music_access()
	endpoint, p256dh, auth = _clean_subscription(subscription)
	h = _hash(endpoint)
	name = frappe.db.get_value("Music Push Subscription", {"endpoint_hash": h}, "name")
	values = {"user": frappe.session.user, "endpoint": endpoint, "p256dh": p256dh, "auth": auth,
	          "device": _device_label(), "failures": 0}
	if name:
		frappe.db.set_value("Music Push Subscription", name, values)
	else:
		name = frappe.get_doc({"doctype": "Music Push Subscription", "endpoint_hash": h, **values}).insert(
			ignore_permissions=True).name
	return {"ok": True, "name": name}


@frappe.whitelist(methods=["POST"])
def push_unsubscribe(endpoint=None, name=None):
	"""Remove one of your devices, by its endpoint (this device) or its id."""
	filters = {"user": frappe.session.user}
	if endpoint:
		filters["endpoint_hash"] = _hash(endpoint)
	elif name:
		filters["name"] = name
	else:
		frappe.throw("Nothing to remove.")
	for n in frappe.get_all("Music Push Subscription", filters=filters, pluck="name"):
		frappe.delete_doc("Music Push Subscription", n, ignore_permissions=True, force=True)
	return {"ok": True}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def push_renew(old_endpoint, subscription):
	"""Called by the service worker when the browser replaces a subscription
	(pushsubscriptionchange). Knowing the old endpoint, an unguessable URL,
	is the proof; the new one keeps the old one's user."""
	name = frappe.db.get_value("Music Push Subscription", {"endpoint_hash": _hash(old_endpoint or "")}, "name")
	if not name:
		return {"ok": False}
	endpoint, p256dh, auth = _clean_subscription(subscription)
	frappe.db.set_value("Music Push Subscription", name, {
		"endpoint": endpoint, "endpoint_hash": _hash(endpoint), "p256dh": p256dh, "auth": auth, "failures": 0,
	})
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def push_test():
	"""Send a test notification to all of your devices right away."""
	perms.require_music_access()
	res = deliver([frappe.session.user], {
		"title": "Notifications are on",
		"body": "This is how JBC Music Team alerts will look on this device.",
		"route": "/music/profile", "tag": "test",
	})
	return res


def app_url(route=""):
	return f"{SPA}#{route or '/music/me'}"


def notify(users, title, body="", route="", tag=None):
	"""Queue a push to these users' devices (after the current transaction commits)."""
	users = sorted({u for u in users if u and u != "Guest"})
	if not users:
		return
	if not frappe.db.exists("Music Push Subscription", {"user": ["in", users]}):
		return
	frappe.enqueue(
		"church_management.api.music_push.deliver", queue="short", timeout=300, enqueue_after_commit=True,
		users=users, message={"title": title, "body": body, "route": route, "tag": tag},
	)


def _unread(user):
	return frappe.db.count("Music Team Alert", {"user": user, "is_read": 0})


def deliver(users, message):
	"""Send `message` to every device of these users. Gone subscriptions
	(404/410) are deleted; ones that keep failing are dropped after MAX_FAILURES."""
	private, public = _vapid()
	subject = "mailto:" + (frappe.db.get_value("Email Account", {"default_outgoing": 1}, "email_id") or "admin@jbc-pasig.com")
	subs = frappe.get_all("Music Push Subscription", filters={"user": ["in", list(users)]},
	                      fields=["name", "user", "endpoint", "p256dh", "auth", "failures"])
	sent = failed = removed = 0
	for s in subs:
		payload = {
			"title": (message.get("title") or APP_NAME)[:120],
			"body": (message.get("body") or "")[:400],
			"url": app_url(message.get("route")),
			"tag": message.get("tag") or None,
			"unread": _unread(s.user),
		}
		try:
			status = webpush.send({"endpoint": s.endpoint, "keys": {"p256dh": s.p256dh, "auth": s.auth}},
			                      json.dumps(payload).encode(), private, public, subject,
			                      topic=re.sub(r"[^A-Za-z0-9_-]", "", payload["tag"] or "")[:32] or None)
		except Exception:
			status = 0
			frappe.log_error(frappe.get_traceback(), "Music push send failed")
		if status in (200, 201, 202):
			sent += 1
			frappe.db.set_value("Music Push Subscription", s.name, {"last_success": now_datetime(), "failures": 0},
			                    update_modified=False)
		elif status in (404, 410) or cint(s.failures) + 1 >= MAX_FAILURES:
			removed += 1
			frappe.delete_doc("Music Push Subscription", s.name, ignore_permissions=True, force=True)
		else:
			failed += 1
			frappe.db.set_value("Music Push Subscription", s.name, "failures", cint(s.failures) + 1,
			                    update_modified=False)
	frappe.db.commit()
	return {"devices": len(subs), "sent": sent, "failed": failed, "removed": removed}
