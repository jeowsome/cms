/* JBC Music Team service worker · build __BUILD__
 *
 * Served from /church_management/sw.js (scope /church_management) by
 * church_management/pwa.py. Keeps no copy of the app: pages always load from
 * the network, so every deploy reaches installed apps on their next load.
 * Its jobs: show push notifications, open the app when one is tapped, and an
 * offline notice when there is no connection.
 */
const BASE = "/church_management";
const ICON = "/assets/church_management/images/pwa/icon-192.png";
const BADGE = "/assets/church_management/images/pwa/badge-96.png";
const OFFLINE_CACHE = "jbc-music-offline-v1";
const OFFLINE_URL = BASE + "/offline";

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(OFFLINE_CACHE).then((c) => c.addAll([OFFLINE_URL, ICON])).catch(() => {}),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== OFFLINE_CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

// Page loads go to the network; only when that fails is the offline notice shown.
self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.mode !== "navigate") return;
  event.respondWith(
    fetch(req).catch(() => caches.match(OFFLINE_URL).then((r) => r || Response.error())),
  );
});

function setBadge(n) {
  const nav = self.navigator;
  if (!nav || !nav.setAppBadge) return Promise.resolve();
  return (n > 0 ? nav.setAppBadge(n) : nav.clearAppBadge()).catch(() => {});
}

self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    data = { body: event.data ? event.data.text() : "" };
  }
  const options = {
    body: data.body || "",
    icon: ICON,
    badge: BADGE,
    data: { url: data.url || BASE + "#/music/me" },
  };
  if (data.tag) {
    options.tag = data.tag;
    options.renotify = true;
  }
  event.waitUntil(
    Promise.all([
      self.registration.showNotification(data.title || "JBC Music Team", options),
      typeof data.unread === "number" ? setBadge(data.unread) : null,
      self.clients.matchAll({ type: "window", includeUncontrolled: true })
        .then((list) => list.forEach((c) => c.postMessage({ type: "push", data }))),
    ]),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = new URL((event.notification.data && event.notification.data.url) || BASE + "#/music/me", self.location.origin).href;
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
      const open = list.find((c) => new URL(c.url).pathname.replace(/\/$/, "") === BASE);
      if (open) {
        open.postMessage({ type: "open", url });
        return open.focus();
      }
      return self.clients.openWindow(url);
    }),
  );
});

// The browser replaced this device's subscription: register the new one, with
// the old endpoint as proof (no login cookie in a service worker request).
self.addEventListener("pushsubscriptionchange", (event) => {
  const old = event.oldSubscription;
  const opts = (old && old.options) || null;
  event.waitUntil(
    (event.newSubscription ? Promise.resolve(event.newSubscription)
      : opts ? self.registration.pushManager.subscribe(opts) : Promise.reject(new Error("no options")))
      .then((sub) => old && fetch("/api/method/church_management.api.music_push.push_renew", {
        method: "POST",
        credentials: "omit",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ old_endpoint: old.endpoint, subscription: sub.toJSON() }),
      }))
      .catch(() => {}),
  );
});
