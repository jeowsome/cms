<script setup>
/** Bell + slide-over feed of the signed-in user's music team alerts (realtime). */
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useMusicBadges } from "@/stores/musicBadges";
import { useRouter } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { toast } from "@/composables/useMusicToasts";
import { timeAgo } from "@/utils/musicFormat";

const API = "church_management.api.music_schedule.";
const router = useRouter();
const open = ref(false);
const alerts = ref([]);
const loading = ref(false);
// The unread count is shared with the page badges (opening a page reads its alerts).
const badges = useMusicBadges();
const unread = computed(() => badges.unread);
watch(() => badges.readTick, () => load());

const ICONS = {
  assignment: { cls: "bg-rose-100 text-rose-700", d: "M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25m-18 0A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75m-18 0v-7.5A2.25 2.25 0 0 1 5.25 9h13.5A2.25 2.25 0 0 1 21 11.25v7.5" },
  activity: { cls: "bg-amber-100 text-amber-700", d: "M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25m-18 0A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75m-18 0v-7.5A2.25 2.25 0 0 1 5.25 9h13.5A2.25 2.25 0 0 1 21 11.25v7.5" },
  auto_fill: { cls: "bg-violet-100 text-violet-700", d: "M7.5 21 3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" },
  open_slot: { cls: "bg-amber-100 text-amber-700", d: "M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z" },
  decline: { cls: "bg-amber-100 text-amber-700", d: "M12 9v3.75m-9.303 3.376c-.866 1.5.217 3.374 1.948 3.374h14.71c1.73 0 2.813-1.874 1.948-3.374L13.949 3.378c-.866-1.5-3.032-1.5-3.898 0L2.697 16.126ZM12 15.75h.007v.008H12v-.008Z" },
  rotation: { cls: "bg-emerald-100 text-emerald-700", d: "M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99" },
  swap: { cls: "bg-sky-100 text-sky-700", d: "M7.5 21 3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" },
  attendance: { cls: "bg-stone-200 text-stone-700", d: "M9 12.75 11.25 15 15 9.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" },
  rest: { cls: "bg-amber-100 text-amber-700", d: "M21.752 15.002A9.72 9.72 0 0 1 18 15.75c-5.385 0-9.75-4.365-9.75-9.75 0-1.33.266-2.597.748-3.752A9.753 9.753 0 0 0 3 11.25C3 16.635 7.365 21 12.75 21a9.753 9.753 0 0 0 9.002-5.998Z" },
  general: { cls: "bg-stone-200 text-stone-700", d: "M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0" },
};
const icon = (t) => ICONS[t] || ICONS.general;

async function load() {
  loading.value = true;
  try {
    const r = await call(API + "list_my_alerts", { limit: 40 });
    alerts.value = r.alerts || [];
    if (!badges.loaded) badges.unread = r.unread || 0;
  } catch {
    /* the bell stays quiet when offline */
  } finally {
    loading.value = false;
  }
}

useRealtime("music_alert", (a) => {
  alerts.value.unshift({ ...a, is_read: 0, creation: new Date().toISOString() });
  toast({ title: a.title, body: a.detail, tone: a.alert_type === "open_slot" ? "warning" : "info" });
});

async function openItem(a) {
  if (!a.is_read) {
    a.is_read = 1;
    call(API + "mark_alerts_read", { names: JSON.stringify([a.name]) }).then(() => badges.refresh()).catch(() => {});
  }
  open.value = false;
  if (a.route) router.push(a.route);
}

async function markAll() {
  alerts.value.forEach((a) => (a.is_read = 1));
  await call(API + "mark_alerts_read", {}).catch(() => {});
  badges.refresh();
}

function onKey(e) {
  if (e.key === "Escape") open.value = false;
}
onMounted(() => {
  load();
  document.addEventListener("keydown", onKey);
});
onBeforeUnmount(() => document.removeEventListener("keydown", onKey));

const badge = computed(() => (unread.value > 9 ? "9+" : unread.value));
</script>

<template>
  <button
    class="relative flex h-10 w-10 items-center justify-center rounded-xl text-stone-600 transition hover:bg-stone-100 hover:text-stone-900"
    :aria-label="`Notifications${unread ? ` (${unread} unread)` : ''}`"
    @click="open = true; load()"
  >
    <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" :d="ICONS.general.d" /></svg>
    <span
      v-if="unread"
      class="absolute right-1 top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white ring-2 ring-white"
    >{{ badge }}</span>
  </button>

  <Teleport to="body">
    <Transition name="mt-drawer">
      <div v-if="open" class="fixed inset-0 z-[65] flex justify-end">
        <div class="absolute inset-0 bg-stone-950/40" @click="open = false" />
        <aside class="mt-drawer-panel relative flex h-full w-full max-w-md flex-col bg-[#faf8f5] shadow-2xl" aria-label="Notifications">
          <div class="flex items-center justify-between border-b border-stone-200 bg-white px-5 py-4">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-[0.14em] text-rose-700">Music team</p>
              <h2 class="font-display text-lg font-bold text-stone-900">Notifications</h2>
            </div>
            <div class="flex items-center gap-1">
              <button v-if="unread" class="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-stone-600 hover:bg-stone-100" @click="markAll">Mark all read</button>
              <button class="flex h-9 w-9 items-center justify-center rounded-xl text-stone-400 hover:bg-stone-100 hover:text-stone-700" aria-label="Close" @click="open = false">
                <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" /></svg>
              </button>
            </div>
          </div>
          <div class="flex-1 overflow-y-auto p-3">
            <div v-if="!alerts.length && !loading" class="px-6 py-16 text-center">
              <p class="text-sm font-semibold text-stone-700">You're all caught up</p>
              <p class="mt-1 text-[13px] text-stone-500">New slots, fill-ins and rotation news show up here.</p>
            </div>
            <button
              v-for="a in alerts"
              :key="a.name"
              class="mb-1.5 flex w-full items-start gap-3 rounded-2xl p-3 text-left transition hover:bg-white hover:shadow-sm"
              :class="a.is_read ? '' : 'bg-white shadow-sm ring-1 ring-rose-100'"
              @click="openItem(a)"
            >
              <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl" :class="icon(a.alert_type).cls">
                <svg class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" :d="icon(a.alert_type).d" /></svg>
              </span>
              <span class="min-w-0 flex-1">
                <span class="flex items-start justify-between gap-2">
                  <span class="text-sm font-semibold leading-snug text-stone-900">{{ a.title }}</span>
                  <span v-if="!a.is_read" class="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-rose-600" />
                </span>
                <span v-if="a.detail" class="mt-0.5 block text-[13px] leading-snug text-stone-500">{{ a.detail }}</span>
                <span class="mt-1 block text-[11px] font-medium text-stone-500">{{ timeAgo(a.creation) }}</span>
              </span>
            </button>
          </div>
        </aside>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.mt-drawer-enter-active, .mt-drawer-leave-active { transition: opacity 0.2s ease; }
.mt-drawer-enter-active .mt-drawer-panel, .mt-drawer-leave-active .mt-drawer-panel { transition: transform 0.26s cubic-bezier(0.16, 1, 0.3, 1); }
.mt-drawer-enter-from, .mt-drawer-leave-to { opacity: 0; }
.mt-drawer-enter-from .mt-drawer-panel, .mt-drawer-leave-to .mt-drawer-panel { transform: translateX(100%); }
</style>
