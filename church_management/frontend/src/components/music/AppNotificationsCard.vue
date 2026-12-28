<script setup>
/**
 * My profile → "App & notifications": install JBC Music Team, turn phone
 * notifications on/off for this device, see the other devices that get them,
 * and check for app updates.
 */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useSessionStore } from "@/stores/session";
import {
  BUILD_ID, deviceSubscription, installApp, installPrompt, installed, isIOS, newerBuildOut,
  pushState, turnOffPush, turnOnPush,
} from "@/pwa";

const API = "church_management.api.music_push.";
const session = useSessionStore();

const state = ref(pushState());
const on = ref(false);
const thisHash = ref("");
const devices = ref([]);
const busy = ref("");
const msg = ref("");
const err = ref("");

async function sha256(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function load() {
  state.value = pushState();
  const sub = await deviceSubscription().catch(() => null);
  thisHash.value = sub ? await sha256(sub.endpoint).catch(() => "") : "";
  try {
    devices.value = (await call(API + "push_config")).devices || [];
  } catch {
    devices.value = [];
  }
  on.value = !!thisHash.value && devices.value.some((d) => d.endpoint_hash === thisHash.value);
}

async function run(kind, fn, done) {
  busy.value = kind;
  msg.value = "";
  err.value = "";
  try {
    const r = await fn();
    msg.value = typeof done === "function" ? done(r) : done || "";
  } catch (e) {
    err.value = e?.message || "Something went wrong.";
  } finally {
    busy.value = "";
    await load();
  }
}

const turnOn = () => run("on", () => turnOnPush(session.user), "Notifications are on for this device.");
const turnOff = () => run("off", () => turnOffPush(), "Notifications are off for this device.");
const sendTest = () => run("test", () => call(API + "push_test"), (r) =>
  r?.sent ? `Test sent to ${r.sent} device${r.sent === 1 ? "" : "s"}. It should appear in a few seconds.` : "No device took the test. Try turning notifications off and on again.");
const removeDevice = (d) => run("rm-" + d.name, () => call(API + "push_unsubscribe", { name: d.name }), "Device removed.");
const install = () => run("install", () => installApp(), (ok) => (ok ? "Installed. Open JBC Music Team from your home screen or apps." : ""));

const updateMsg = ref("");
async function checkUpdate() {
  busy.value = "update";
  updateMsg.value = "";
  if (await newerBuildOut()) {
    updateMsg.value = "A new version is out. Reloading…";
    sessionStorage.setItem("cm-updated", "1");
    setTimeout(() => window.location.reload(), 600);
  } else {
    updateMsg.value = "You have the latest version.";
  }
  busy.value = "";
}

function when(dt) {
  if (!dt) return "No notifications delivered yet";
  const d = new Date(String(dt).replace(" ", "T"));
  return "Last notified " + d.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

const otherDevices = computed(() => devices.value.filter((d) => d.endpoint_hash !== thisHash.value));
const ios = isIOS();

onMounted(load);
const APP_ICON = "/assets/church_management/images/pwa/icon-192.png";
</script>

<template>
  <div id="app-notifications" class="bg-white rounded-2xl shadow-xl ring-1 ring-ink-100 overflow-hidden scroll-mt-20">
    <div class="px-6 py-4 border-b border-ink-100 flex items-center gap-3">
      <img :src="APP_ICON" alt="" class="w-10 h-10 rounded-xl ring-1 ring-ink-100" />
      <div>
        <div class="text-[10px] font-black uppercase tracking-widest text-rose-700">App &amp; notifications</div>
        <h2 class="font-display font-bold text-lg text-ink-900 mt-0.5">JBC Music Team on your phone</h2>
      </div>
    </div>

    <div class="px-6 py-5 space-y-5">
      <!-- Notifications on this device -->
      <section>
        <h3 class="text-[10px] font-black uppercase tracking-widest text-ink-700 mb-2">Notifications on this device</h3>

        <template v-if="state === 'ready'">
          <div v-if="on" class="flex flex-wrap items-center gap-2">
            <span class="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-[12px] font-bold text-emerald-700 ring-1 ring-emerald-200">
              <span class="w-2 h-2 rounded-full bg-emerald-500" aria-hidden="true" /> On
            </span>
            <button :disabled="!!busy" class="px-3 py-1.5 rounded-lg bg-ink-50 hover:bg-ink-100 text-[12px] font-bold text-ink-700 disabled:opacity-50" @click="sendTest">
              {{ busy === "test" ? "Sending…" : "Send a test" }}
            </button>
            <button :disabled="!!busy" class="px-3 py-1.5 rounded-lg text-[12px] font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50" @click="turnOff">
              {{ busy === "off" ? "Turning off…" : "Turn off" }}
            </button>
          </div>
          <div v-else>
            <p class="text-[13px] text-ink-600 leading-relaxed">
              Get a notification when you're scheduled, asked to fill in or swap, and when songs or practice are set, even when the app is closed.
            </p>
            <button :disabled="!!busy" class="mt-3 px-4 py-2.5 rounded-xl text-sm font-bold bg-rose-600 text-white hover:bg-rose-700 disabled:opacity-50" @click="turnOn">
              {{ busy === "on" ? "Turning on…" : "Turn on notifications" }}
            </button>
          </div>
        </template>

        <div v-else-if="state === 'install-first'" class="rounded-xl bg-amber-50 ring-1 ring-amber-200 p-4 text-[13px] text-amber-950">
          <p class="font-bold">On iPhone and iPad, add the app to your Home Screen first.</p>
          <ol class="mt-2 space-y-1.5 list-decimal pl-5">
            <li>In Safari, tap the <strong>Share</strong> button
              <svg class="inline w-4 h-4 -mt-1" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-label="Share"><path stroke-linecap="round" stroke-linejoin="round" d="M9 8.25H7.5a2.25 2.25 0 0 0-2.25 2.25v9a2.25 2.25 0 0 0 2.25 2.25h9a2.25 2.25 0 0 0 2.25-2.25v-9a2.25 2.25 0 0 0-2.25-2.25H15m0-3-3-3m0 0-3 3m3-3V15" /></svg>.
            </li>
            <li>Choose <strong>Add to Home Screen</strong>, then <strong>Add</strong>.</li>
            <li>Open <strong>JBC Music Team</strong> from your Home Screen, sign in, and come back to My profile to turn on notifications.</li>
          </ol>
          <p class="mt-2 text-[12px] text-amber-800">Needs iOS 16.4 or newer.</p>
        </div>

        <p v-else-if="state === 'blocked'" class="rounded-xl bg-rose-50 ring-1 ring-rose-200 p-3 text-[13px] text-rose-800">
          Notifications are blocked for this site. Allow notifications for jbc-pasig.com in your phone or browser settings, then come back here.
        </p>

        <p v-else class="rounded-xl bg-ink-50 p-3 text-[13px] text-ink-600">
          This browser can't show notifications. Use Chrome on Android or a laptop, or on iPhone add the app to your Home Screen from Safari.
        </p>
      </section>

      <!-- Install -->
      <section v-if="!(state === 'install-first')">
        <h3 class="text-[10px] font-black uppercase tracking-widest text-ink-700 mb-2">App</h3>
        <p v-if="installed" class="text-[13px] text-ink-600">You're using the installed app.</p>
        <div v-else-if="installPrompt">
          <p class="text-[13px] text-ink-600">Install JBC Music Team for a home-screen icon that opens straight to your schedule.</p>
          <button :disabled="!!busy" class="mt-2 px-4 py-2 rounded-xl text-sm font-bold bg-ink-900 text-white hover:bg-ink-800 disabled:opacity-50" @click="install">
            Install JBC Music Team
          </button>
        </div>
        <p v-else class="text-[13px] text-ink-600">
          To install, open your browser's menu and choose <strong>Install app</strong> or <strong>Add to Home screen</strong>.
        </p>
      </section>

      <div v-if="err" class="text-sm rounded-lg px-3 py-2 bg-rose-50 text-rose-700 border border-rose-200">{{ err }}</div>
      <div v-if="msg" class="text-sm rounded-lg px-3 py-2 bg-emerald-50 text-emerald-700 border border-emerald-200">{{ msg }}</div>

      <!-- Other devices -->
      <section v-if="otherDevices.length">
        <h3 class="text-[10px] font-black uppercase tracking-widest text-ink-700 mb-1">Your other devices</h3>
        <ul class="divide-y divide-ink-100">
          <li v-for="d in otherDevices" :key="d.name" class="py-2 flex items-center gap-2">
            <div class="flex-1 min-w-0">
              <div class="text-sm font-semibold text-ink-900">{{ d.device || "Device" }}</div>
              <div class="text-[11px] text-ink-500">{{ when(d.last_success) }}</div>
            </div>
            <button :disabled="!!busy" class="text-[11px] text-ink-400 hover:text-rose-700 disabled:opacity-50" @click="removeDevice(d)">Remove</button>
          </li>
        </ul>
      </section>

      <!-- Version -->
      <section class="flex flex-wrap items-center gap-x-3 gap-y-1 pt-3 border-t border-ink-100 text-[11px] text-ink-500">
        <span>Version {{ BUILD_ID }}</span>
        <button :disabled="busy === 'update'" class="font-semibold text-rose-700 hover:underline disabled:opacity-50" @click="checkUpdate">Check for updates</button>
        <span v-if="updateMsg" class="text-ink-700">{{ updateMsg }}</span>
      </section>
    </div>
  </div>
</template>
