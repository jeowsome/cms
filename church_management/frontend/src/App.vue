<script setup>
import { RouterView, useRoute, useRouter } from "vue-router";
import AppSidebar from "@/components/AppSidebar.vue";
import BottomNav from "@/components/BottomNav.vue";
import ViewAsBanner from "@/components/ViewAsBanner.vue";
import { useWindowSize } from "@vueuse/core";
import { computed, onMounted, ref, watch } from "vue";
import { useSessionStore } from "@/stores/session";
import { useMusicBadges } from "@/stores/musicBadges";
import { useRealtime } from "@/composables/useRealtime";
import { hasUnsaved } from "@/utils/unsaved";
import {
  BUILD_ID, enablePwa, initPwa, newerBuildOut, setIconBadge, syncPush, updateServiceWorker,
} from "@/pwa";

const { width } = useWindowSize();
const isMobile = computed(() => width.value < 768);
const route = useRoute();
const router = useRouter();
const session = useSessionStore();

// Mission-donation approval alerts. The server targets these events at
// donation admins only; the flag check is a second line of defense.
const toasts = ref([]);
let toastSeq = 0;

function dismissToast(id) {
  toasts.value = toasts.value.filter((t) => t.id !== id);
}

function openToast(t) {
  dismissToast(t.id);
  router.push(`/donations/${encodeURIComponent(t.donation)}`);
}

function peso(v) {
  return new Intl.NumberFormat("en-PH", { style: "currency", currency: "PHP" }).format(v || 0);
}

useRealtime("donation_event", (msg) => {
  if (!session.isDonationAdmin) return;
  if (msg?.action !== "mission_pending") return;
  const p = msg.payload || {};
  const id = ++toastSeq;
  toasts.value.push({ id, ...p });
  setTimeout(() => dismissToast(id), 12000);
});

const showChrome = computed(() => {
  if (route.meta?.chrome === false) return false;
  if (session.isGuest) return false;
  return true;
});

onMounted(() => { if (!session.ready) session.refresh(); });

// JBC Music Team app (PWA): installable from the music pages, phone
// notifications, and the number on the app icon.
const badges = useMusicBadges();
const pwaRoute = (path) => path.startsWith("/music") || path === "/login";
router.afterEach((to) => { if (pwaRoute(to.path)) enablePwa(); });
initPwa({ router, onPush: () => badges.refresh() });
watch(() => [session.ready, session.user, session.hasMusicAccess], ([ready, user, music]) => {
  if (ready && music) syncPush(user);
}, { immediate: true });
watch(() => badges.unread, (n) => { if (session.hasMusicAccess) setIconBadge(n); });

// Updates. A tab left open, or the installed app resumed from the background,
// keeps running the bundle it loaded. When a newer build is deployed, reload
// to pick it up: straight away when the app is opened or comes back to the
// screen, but while someone is using it (the 15-minute check) or has unsaved
// changes, show a "new version" bar instead of pulling the page from under them.
const updateReady = ref(false);
const justUpdated = ref(sessionStorage.getItem("cm-updated") === "1");
sessionStorage.removeItem("cm-updated");
if (justUpdated.value) setTimeout(() => { justUpdated.value = false; }, 5000);

async function entryGone() {
  // Entry file names are salted per build and old ones are deleted on deploy.
  try {
    const res = await fetch(import.meta.url, { method: "HEAD", cache: "no-store" });
    return res.status === 404;
  } catch {
    return false; // offline: try again next time
  }
}

function reloadForUpdate() {
  const key = "cm_reload_" + BUILD_ID;
  if (sessionStorage.getItem(key)) {
    // Already reloaded once for this and still old: let the person retry.
    updateReady.value = true;
    return;
  }
  sessionStorage.setItem(key, "1");
  sessionStorage.setItem("cm-updated", "1");
  window.location.reload();
}

async function checkBuild(quiet = true) {
  if (updateReady.value) return;
  if (!(await newerBuildOut()) && !(await entryGone())) return;
  updateServiceWorker();
  if (!quiet || hasUnsaved()) updateReady.value = true;
  else reloadForUpdate();
}

function applyUpdate() {
  if (hasUnsaved() && !window.confirm("You have unsaved changes. Reload and lose them?")) return;
  sessionStorage.setItem("cm-updated", "1");
  window.location.reload();
}

onMounted(() => {
  checkBuild();
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") {
      checkBuild();
      updateServiceWorker();
    }
  });
  setInterval(() => checkBuild(document.visibilityState !== "visible"), 15 * 60 * 1000);
});
</script>

<template>
  <div class="flex h-[100dvh] flex-col">
  <ViewAsBanner />
  <div v-if="!showChrome" class="min-h-0 flex-1 overflow-y-auto bg-[#f0eee9]">
    <RouterView />
  </div>

  <div v-else class="flex min-h-0 flex-1 bg-gray-50 overflow-hidden">
    <AppSidebar v-if="!isMobile" />
    <main class="flex-1 flex flex-col overflow-hidden">
      <div id="main-scroll-area" class="flex-1 overflow-y-auto" :class="isMobile ? 'pb-16' : ''">
        <RouterView />
      </div>
    </main>
    <BottomNav v-if="isMobile" />
  </div>
  </div>

  <!-- A newer version of the app is out -->
  <Teleport to="body">
    <div v-if="updateReady" role="status"
      class="fixed left-1/2 -translate-x-1/2 bottom-20 md:bottom-6 z-[90] w-[calc(100vw-2rem)] max-w-md rounded-2xl bg-emerald-900 text-white shadow-2xl px-4 py-3 flex items-center gap-3 anim-pop">
      <svg class="w-5 h-5 text-yellow-300 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true">
        <path stroke-linecap="round" stroke-linejoin="round" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99" />
      </svg>
      <p class="flex-1 text-sm leading-snug">A new version of the app is ready.</p>
      <button class="shrink-0 rounded-full bg-yellow-300 text-emerald-950 px-3.5 py-1.5 text-sm font-bold hover:bg-yellow-200" @click="applyUpdate">Reload</button>
      <button class="shrink-0 w-7 h-7 rounded-full flex items-center justify-center text-emerald-200 hover:text-white" aria-label="Later" @click="updateReady = false">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
      </button>
    </div>
    <div v-else-if="justUpdated" role="status"
      class="fixed left-1/2 -translate-x-1/2 bottom-20 md:bottom-6 z-[90] rounded-full bg-emerald-900 text-white shadow-xl px-4 py-2 text-sm font-semibold anim-pop">
      Updated to the latest version
    </div>
  </Teleport>

  <!-- Mission approval notifications (donation admins) -->
  <Teleport to="body">
    <div v-if="toasts.length" class="fixed top-4 right-4 z-[70] space-y-2 w-[calc(100vw-2rem)] max-w-sm">
      <div
        v-for="t in toasts"
        :key="t.id"
        class="bg-white rounded-2xl shadow-2xl ring-1 ring-amber-200 p-4 anim-pop cursor-pointer hover:ring-amber-300 transition"
        @click="openToast(t)"
      >
        <div class="flex items-start gap-3">
          <div class="w-9 h-9 rounded-full bg-amber-100 text-amber-700 flex items-center justify-center shrink-0">
            <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" />
            </svg>
          </div>
          <div class="min-w-0 flex-1">
            <p class="text-sm font-bold text-gray-900">Mission donation needs approval</p>
            <p class="text-xs text-gray-500 mt-0.5 truncate">
              {{ t.department }} · {{ t.year }} — {{ t.count }} {{ t.count === 1 ? "entry" : "entries" }},
              <span class="font-semibold text-gray-700">{{ peso(t.total) }}</span>
            </p>
            <p class="text-[11px] text-gray-400 mt-0.5 truncate">by {{ t.by }} · tap to review</p>
          </div>
          <button
            class="w-6 h-6 rounded-md flex items-center justify-center text-gray-300 hover:text-gray-500 shrink-0"
            aria-label="Dismiss"
            @click.stop="dismissToast(t.id)"
          >
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
