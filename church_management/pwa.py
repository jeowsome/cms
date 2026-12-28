"""The JBC Music Team installable app (PWA): service worker, web manifest,
offline notice and the build id the app checks to know an update is out.

Served by Frappe (page_renderer hook), not as /assets files: the service worker
must live under /church_management to control the app, and none of these may
be cached for a year by nginx like /assets are.
"""
import json
import re

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer
from werkzeug.wrappers import Response

APP_NAME = "JBC Music Team"
THEME = "#064e3b"
IMG = "/assets/church_management/images/pwa/"


def build_id():
	"""The salt in the current bundle's file names (see frontend/vite.config.js)."""
	from church_management.www.church_management import get_spa_assets

	m = re.search(r"index-([a-z0-9]+)\.js$", get_spa_assets().get("spa_js") or "")
	return m.group(1) if m else "dev"


def manifest():
	return {
		"name": APP_NAME,
		"short_name": APP_NAME,
		"description": "Schedules, songs and lineups for the Jezreel Baptist Church Pasig music team.",
		"id": "/church_management?app=music",
		"start_url": "/church_management?source=pwa#/music/me",
		"scope": "/church_management",
		"display": "standalone",
		"orientation": "portrait",
		"background_color": THEME,
		"theme_color": THEME,
		"icons": [
			{"src": IMG + "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
			{"src": IMG + "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
			{"src": IMG + "maskable-192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
			{"src": IMG + "maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
		],
		"shortcuts": [
			{"name": "My schedule", "url": "/church_management?source=pwa#/music/me"},
			{"name": "Songs", "url": "/church_management?source=pwa#/music/songs"},
		],
	}


OFFLINE_HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Offline · JBC Music Team</title>
<style>body{margin:0;min-height:100vh;display:flex;flex-direction:column;align-items:center;justify-content:center;
gap:14px;background:#064e3b;color:#d1fae5;font-family:system-ui,sans-serif;text-align:center;padding:24px}
img{width:96px;height:96px;border-radius:24px}h1{margin:0;font-size:20px;color:#fff}p{margin:0;max-width:320px;line-height:1.5}
button{margin-top:8px;padding:10px 20px;border-radius:999px;border:0;background:#facc15;color:#064e3b;font-weight:700;font-size:15px}</style>
</head><body><img src="/assets/church_management/images/pwa/icon-192.png" alt="">
<h1>You're offline</h1><p>JBC Music Team needs an internet connection. Check your data or Wi-Fi, then try again.</p>
<button onclick="location.reload()">Try again</button></body></html>"""


class PWARenderer(BaseRenderer):
	PATHS = ("church_management/sw.js", "church_management/manifest.webmanifest",
	         "church_management/offline", "church_management/version.json")

	def can_render(self):
		return self.path in self.PATHS

	def render(self):
		headers = {"Cache-Control": "no-cache, must-revalidate"}
		if self.path.endswith("sw.js"):
			with open(frappe.get_app_path("church_management", "templates", "pwa", "sw.js")) as f:
				body = f.read().replace("__BUILD__", build_id())
			headers["Service-Worker-Allowed"] = "/church_management"
			mimetype = "text/javascript"
		elif self.path.endswith("manifest.webmanifest"):
			body, mimetype = json.dumps(manifest(), indent=1), "application/manifest+json"
		elif self.path.endswith("version.json"):
			body, mimetype = json.dumps({"build": build_id()}), "application/json"
			headers["Cache-Control"] = "no-store"
		else:
			body, mimetype = OFFLINE_HTML, "text/html"
		return Response(body, status=200, mimetype=mimetype, headers=headers)
