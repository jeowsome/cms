<script setup>
/**
 * Top of every music team page: title, the sections this user may open, the
 * notification bell, and an avatar menu for their own profile, skills and
 * availability. Page-specific actions go in the default slot. With a `strip`
 * slot, only the tabs and the strip stay pinned while the page scrolls.
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useSessionStore } from "@/stores/session";
import { useMusicBadges } from "@/stores/musicBadges";
import { useRealtime } from "@/composables/useRealtime";
import NotificationsDrawer from "@/components/music/NotificationsDrawer.vue";
import QuickAvailability from "@/components/music/QuickAvailability.vue";
import MusicToasts from "@/components/music/MusicToasts.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";
import ViewAsSheet from "@/components/ViewAsSheet.vue";

defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: "" },
});

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const quickAvail = ref(false);
const menuOpen = ref(false);
const viewAs = ref(false);
const menuRoot = ref(null);
const badges = useMusicBadges();

// Sections by permission: everyone has their schedule and the songs;
// Music Team Leader / Admin also manage the whole team.
const tabs = computed(() => {
  const t = [];
  const mine = session.churchMember || !session.isLeader;
  if (session.isLeader) t.push({ label: "Lineups", to: "/music/lineup" });
  if (mine) t.push({ label: "My schedule", to: "/music/me" });
  // Leaders see every lineup on their own page; this one is for everyone else.
  if (!session.isLeader) t.push({ label: "Team lineups", to: "/music/services" });
  if (session.isLeader) {
    t.push({ label: "Team & KPIs", to: "/music/team" });
    t.push({ label: "Rotation", to: "/music/rotation" });
  }
  if (!session.isLeader && session.churchMember) t.push({ label: "Availability", to: "/music/availability" });
  t.push({ label: "Songs", to: "/music/songs" });
  if (session.isLeader) {
    t.push({ label: "Sign-ups", to: "/music/registrations" });
    t.push({ label: "Announce", to: "/music/notify" });
  }
  return t;
});

const menu = computed(() => {
  const m = [{ label: "My profile", to: "/music/profile", hint: "Name, photo, password" }];
  if (session.churchMember) {
    if (session.isLeader) m.push({ label: "Skills & availability", to: "/music/availability", hint: "Roles you play, dates away" });
    m.push({ label: "Serving rhythm", to: "/music/rhythm", hint: "Your recent services and rest" });
  }
  return m;
});

function isActive(to) {
  return route.path === to || route.path.startsWith(to + "/");
}

// Badges: opening a page marks its updates seen. An update that arrives while
// the page is open (and the window is in view) counts as seen too.
const currentTab = computed(() => [...tabs.value, ...menu.value].map((t) => t.to).find(isActive) || null);
const badgeText = (n) => (n > 9 ? "9+" : String(n));
const menuBadge = computed(() => menu.value.reduce((s, m) => s + badges.count(m.to), 0));
function seeCurrent() {
  if (currentTab.value && !document.hidden) badges.markSeen(currentTab.value);
}
async function refreshBadges() {
  await badges.refresh();
  if (currentTab.value && badges.count(currentTab.value)) seeCurrent();
}
watch(currentTab, seeCurrent);
useRealtime("music_alert", refreshBadges);
useRealtime("music_team_event", (m) => {
  if ((m?.action || "").startsWith("registration")) refreshBadges();
});
function onVisible() {
  if (!document.hidden) refreshBadges();
}
function go(to) {
  menuOpen.value = false;
  router.push(to);
}
async function signOut() {
  menuOpen.value = false;
  await session.logout();
  router.replace("/login");
}

// The title part's height: how far the header may scroll off when it has a strip.
const topPart = ref(null);
const topHeight = ref(0);
let sizer = null;
onMounted(() => {
  sizer = new ResizeObserver(() => { topHeight.value = topPart.value?.offsetHeight || 0; });
  sizer.observe(topPart.value);
});
onBeforeUnmount(() => sizer?.disconnect());

function onDoc(e) {
  if (menuOpen.value && menuRoot.value && !menuRoot.value.contains(e.target)) menuOpen.value = false;
}
function onKey(e) {
  if (e.key === "Escape") menuOpen.value = false;
}
onMounted(() => {
  document.addEventListener("click", onDoc);
  document.addEventListener("keydown", onKey);
  document.addEventListener("visibilitychange", onVisible);
  seeCurrent();
  badges.refresh();
});
onBeforeUnmount(() => {
  document.removeEventListener("click", onDoc);
  document.removeEventListener("keydown", onKey);
  document.removeEventListener("visibilitychange", onVisible);
});

const roleLabel = computed(() => {
  if (session.isAdmin) return "Administrator";
  if (session.isLeader) return "Music Team Leader";
  return "Music team";
});
</script>

<template>
  <header
    class="sticky top-0 z-30 border-b border-stone-200/80 bg-white/90 backdrop-blur-md"
    :style="$slots.strip ? { top: `-${topHeight}px` } : undefined"
  >
    <div ref="topPart">
    <div class="flex items-center gap-3 px-4 pt-3 md:px-6">
      <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-rose-600 to-rose-900 text-white shadow-sm shadow-rose-900/20">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="h-5 w-5">
          <path stroke-linecap="round" stroke-linejoin="round" d="M9 9l10.5-3m0 6.553v3.75a2.25 2.25 0 01-1.632 2.163l-1.32.377a1.803 1.803 0 11-.99-3.467l2.31-.66a2.25 2.25 0 001.632-2.163zm0 0V2.25L9 5.25v10.303m0 0v3.75a2.25 2.25 0 01-1.632 2.163l-1.32.377a1.803 1.803 0 01-.99-3.467l2.31-.66A2.25 2.25 0 009 15.553z" />
        </svg>
      </div>
      <div class="min-w-0 flex-1">
        <p class="text-[11px] font-bold uppercase tracking-[0.14em] text-rose-700">Music team</p>
        <h1 class="truncate font-display text-lg font-bold leading-tight text-stone-900 md:text-xl">{{ title }}</h1>
        <p v-if="subtitle" class="truncate text-xs text-stone-500">{{ subtitle }}</p>
      </div>

      <div class="hidden items-center gap-2 md:flex"><slot /></div>

      <NotificationsDrawer />

      <!-- Me: profile, skills & availability -->
      <div ref="menuRoot" class="relative">
        <button
          class="relative flex items-center rounded-full p-0.5 ring-2 transition"
          :class="menuOpen ? 'ring-rose-300' : 'ring-transparent hover:ring-stone-200'"
          aria-haspopup="menu"
          :aria-expanded="menuOpen"
          aria-label="My profile and availability"
          @click.stop="menuOpen = !menuOpen"
        >
          <MusicAvatar :id="session.churchMember || session.user || ''" :name="session.displayName || session.user || ''" :src="session.userImage || ''" :size="36" />
          <span v-if="menuBadge" class="absolute -right-0.5 -top-0.5 h-3 w-3 rounded-full bg-rose-600 ring-2 ring-white" aria-hidden="true" />
        </button>
        <div
          v-if="menuOpen"
          role="menu"
          class="absolute right-0 top-12 z-50 w-72 overflow-hidden rounded-2xl bg-white shadow-2xl ring-1 ring-stone-200"
        >
          <div class="border-b border-stone-100 bg-stone-50/80 px-4 py-3">
            <p class="truncate text-sm font-semibold text-stone-900">{{ session.displayName || session.user }}</p>
            <p v-if="session.displayName && session.displayName !== session.user" class="truncate text-[11px] text-stone-500">{{ session.user }}</p>
            <p class="text-xs text-stone-500">{{ roleLabel }}<template v-if="!session.churchMember && !session.isAdmin"> · not linked to the team yet</template></p>
          </div>
          <div class="p-1.5">
            <button
              v-for="m in menu" :key="m.to" role="menuitem"
              class="flex w-full flex-col rounded-xl px-3 py-2 text-left transition hover:bg-stone-100"
              :class="isActive(m.to) ? 'bg-rose-50' : ''"
              @click="go(m.to)"
            >
              <span class="flex items-center gap-1.5 text-sm font-semibold" :class="isActive(m.to) ? 'text-rose-800' : 'text-stone-800'">
                {{ m.label }}
                <span v-if="badges.count(m.to) && !isActive(m.to)" class="inline-flex min-w-[18px] items-center justify-center rounded-full bg-rose-600 px-1.5 text-[10px] font-bold leading-[18px] text-white">{{ badgeText(badges.count(m.to)) }}</span>
              </span>
              <span class="text-xs text-stone-500">{{ m.hint }}</span>
            </button>
            <button
              v-if="session.churchMember" role="menuitem"
              class="flex w-full flex-col rounded-xl px-3 py-2 text-left transition hover:bg-stone-100"
              @click="menuOpen = false; quickAvail = true"
            >
              <span class="text-sm font-semibold text-stone-800">I'm away…</span>
              <span class="text-xs text-stone-500">Quickly block dates you can't serve</span>
            </button>
          </div>
          <div v-if="session.user === 'Administrator'" class="border-t border-stone-100 p-1.5">
            <button
              role="menuitem"
              class="flex w-full flex-col rounded-xl px-3 py-2 text-left transition hover:bg-stone-100"
              @click="menuOpen = false; viewAs = true"
            >
              <span class="text-sm font-semibold text-stone-800">View as someone…</span>
              <span class="text-xs text-stone-500">See the app as another account and act for them</span>
            </button>
          </div>
          <div class="border-t border-stone-100 p-1.5">
            <button role="menuitem" class="w-full rounded-xl px-3 py-2 text-left text-sm font-semibold text-rose-700 hover:bg-rose-50" @click="signOut">Sign out</button>
          </div>
        </div>
      </div>
    </div>

    <div v-if="$slots.default" class="flex items-center gap-2 overflow-x-auto px-4 pt-2 scrollbar-hide md:hidden"><slot /></div>
    </div>

    <nav class="mt-2 flex items-center gap-1 overflow-x-auto px-3 scrollbar-hide md:px-5" aria-label="Music team sections">
      <RouterLink
        v-for="t in tabs"
        :key="t.to"
        :to="t.to"
        class="relative shrink-0 rounded-t-lg px-3 pb-2.5 pt-1.5 text-[13px] font-semibold transition-colors"
        :class="isActive(t.to) ? 'text-rose-800' : 'text-stone-500 hover:text-stone-900'"
      >
        {{ t.label }}
        <span
          v-if="badges.count(t.to) && !isActive(t.to)"
          class="ml-1 inline-flex min-w-[18px] items-center justify-center rounded-full bg-rose-600 px-1.5 text-[10px] font-bold leading-[18px] text-white"
          :aria-label="`${badges.count(t.to)} new`"
        >{{ badgeText(badges.count(t.to)) }}</span>
        <span v-if="isActive(t.to)" class="absolute inset-x-2 bottom-0 h-[3px] rounded-full bg-rose-700" />
      </RouterLink>
    </nav>
    <div v-if="$slots.strip" class="border-t border-stone-100"><slot name="strip" /></div>
  </header>

  <QuickAvailability
    v-if="quickAvail && session.churchMember"
    :member="session.churchMember"
    @close="quickAvail = false"
  />
  <ViewAsSheet v-if="viewAs" @close="viewAs = false" />
  <MusicToasts />
</template>
