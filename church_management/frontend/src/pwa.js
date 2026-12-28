/**
 * JBC Music Team as an installable app (PWA) with phone notifications.
 *
 * - On music pages (and the sign-in page) the web manifest and home-screen
 *   tags are added and the service worker (/church_management/sw.js) is registered.
 * - Notifications: Web Push. A device subscribes from My profile; the server
 *   pushes every music team alert to the user's subscribed devices.
 * - Updates: the app compares its build id with /church_management/version.json
 *   (see App.vue); the service worker keeps no copy of the app, so a reload
 *   always gets the latest version.
 */
import { ref } from "vue";
import { call } from "@/composables/useFrappeApi";

const BASE = "/church_management";
const API = "church_management.api.music_push.";
const PUSH_USER_KEY = "cm-push-user";

export const BUILD_ID = typeof __BUILD_ID__ !== "undefined" ? __BUILD_ID__ : "dev";

/** The browser's install prompt (Android/desktop Chrome, Edge), kept until used. */
export const installPrompt = ref(null);
export const installed = ref(isStandalone());

export function isStandalone() {
  return window.matchMedia?.("(display-mode: standalone)").matches || window.navigator.standalone === true;
}

export function isIOS() {
  const ua = navigator.userAgent || "";
  return /iPhone|iPad|iPod/.test(ua) || (ua.includes("Macintosh") && navigator.maxTouchPoints > 1);
}

export function pushSupported() {
  return "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
}

/**
 * What this device can do: "ready" (can turn on), "install-first" (iPhone/iPad
 * in Safari: push only works from the Home Screen app), "blocked" (denied in
 * settings) or "unsupported".
 */
export function pushState() {
  if (isIOS() && !isStandalone()) return "install-first";
  if (!pushSupported()) return "unsupported";
  if (Notification.permission === "denied") return "blocked";
  return "ready";
}

function addHeadTag(tag, attrs) {
  const key = attrs.rel || attrs.name;
  if (document.head.querySelector(`${tag}[data-pwa="${key}"]`)) return;
  const el = document.createElement(tag);
  Object.entries({ ...attrs, "data-pwa": key }).forEach(([k, v]) => el.setAttribute(k, v));
  document.head.appendChild(el);
}

let registration = null;

/** Make this page installable as JBC Music Team. Safe to call on every navigation. */
export function enablePwa() {
  addHeadTag("link", { rel: "manifest", href: BASE + "/manifest.webmanifest" });
  addHeadTag("link", { rel: "apple-touch-icon", href: "/assets/church_management/images/pwa/apple-touch-icon.png" });
  addHeadTag("meta", { name: "theme-color", content: "#064e3b" });
  addHeadTag("meta", { name: "apple-mobile-web-app-capable", content: "yes" });
  addHeadTag("meta", { name: "mobile-web-app-capable", content: "yes" });
  addHeadTag("meta", { name: "apple-mobile-web-app-title", content: "JBC Music Team" });
  addHeadTag("meta", { name: "apple-mobile-web-app-status-bar-style", content: "default" });
  if (!registration && "serviceWorker" in navigator) {
    registration = navigator.serviceWorker
      .register(BASE + "/sw.js", { scope: BASE, updateViaCache: "none" })
      .catch(() => null);
  }
  return registration;
}

/** Ask the browser to fetch a newer service worker, if one was deployed. */
export async function updateServiceWorker() {
  try {
    const reg = await (registration || navigator.serviceWorker?.getRegistration(BASE));
    await reg?.update();
  } catch {
    /* offline */
  }
}

/** Listen for the install prompt and for messages from the service worker. Call once at start-up. */
export function initPwa({ router, onPush }) {
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    installPrompt.value = e;
  });
  window.addEventListener("appinstalled", () => {
    installPrompt.value = null;
    installed.value = true;
  });
  navigator.serviceWorker?.addEventListener("message", (e) => {
    const msg = e.data || {};
    if (msg.type === "open" && msg.url) {
      const hash = new URL(msg.url).hash.replace(/^#/, "");
      if (hash) router.push(hash).catch(() => {});
    } else if (msg.type === "push") {
      onPush?.(msg.data);
    }
  });
}

export async function installApp() {
  const p = installPrompt.value;
  if (!p) return false;
  p.prompt();
  const choice = await p.userChoice.catch(() => null);
  installPrompt.value = null;
  return choice?.outcome === "accepted";
}

function keyBytes(b64) {
  const s = (b64 + "=".repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  return Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
}

function sameKey(sub, publicKey) {
  const k = sub?.options?.applicationServerKey;
  if (!k) return true; // can't tell: keep it
  const a = new Uint8Array(k), b = keyBytes(publicKey);
  return a.length === b.length && a.every((v, i) => v === b[i]);
}

async function swReady() {
  enablePwa();
  return navigator.serviceWorker.ready;
}

/** This device's current subscription, or null. */
export async function deviceSubscription() {
  if (!pushSupported()) return null;
  const reg = await navigator.serviceWorker.getRegistration(BASE);
  return (await reg?.pushManager.getSubscription()) || null;
}

/** Turn on notifications on this device for `user` (asks permission). */
export async function turnOnPush(user) {
  if (pushState() !== "ready") throw new Error("Notifications aren't available on this device yet.");
  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    throw new Error(permission === "denied"
      ? "Notifications are blocked. Allow them for this site in your phone or browser settings."
      : "Notifications weren't allowed.");
  }
  const reg = await swReady();
  const cfg = await call(API + "push_config");
  let sub = await reg.pushManager.getSubscription();
  if (sub && !sameKey(sub, cfg.public_key)) {
    await sub.unsubscribe();
    sub = null;
  }
  if (!sub) {
    try {
      sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(cfg.public_key) });
    } catch (e) {
      throw new Error("This browser couldn't set up notifications. Check your connection and try again"
        + (isIOS() ? "." : ", or use Chrome.") + (e?.message ? ` (${e.message})` : ""));
    }
  }
  await call(API + "push_subscribe", { subscription: JSON.stringify(sub.toJSON()) });
  localStorage.setItem(PUSH_USER_KEY, user);
  return sub;
}

/** Turn off notifications on this device. */
export async function turnOffPush() {
  const sub = await deviceSubscription();
  localStorage.removeItem(PUSH_USER_KEY);
  if (!sub) return;
  try {
    await call(API + "push_unsubscribe", { endpoint: sub.endpoint });
  } catch {
    /* signed out already: the server drops it on the next failed send */
  }
  await sub.unsubscribe().catch(() => {});
}

/**
 * On start-up: if this person turned notifications on here before, make sure
 * the server still has this device (it may have been dropped, or the browser
 * may have replaced the subscription).
 */
export async function syncPush(user) {
  try {
    if (!user || user === "Guest" || localStorage.getItem(PUSH_USER_KEY) !== user) return;
    if (pushState() !== "ready" || Notification.permission !== "granted") return;
    await turnOnPush(user);
  } catch {
    /* try again next start */
  }
}

/** The number on the installed app's icon. */
export function setIconBadge(n) {
  try {
    if (!("setAppBadge" in navigator)) return;
    (n > 0 ? navigator.setAppBadge(n) : navigator.clearAppBadge()).catch(() => {});
  } catch {
    /* not supported */
  }
}

/** True when the server is running a newer build than this page. */
export async function newerBuildOut() {
  try {
    const r = await fetch(BASE + "/version.json", { cache: "no-store", credentials: "same-origin" });
    if (!r.ok) return false;
    const { build } = await r.json();
    return !!build && build !== "dev" && BUILD_ID !== "dev" && build !== BUILD_ID;
  } catch {
    return false;
  }
}
