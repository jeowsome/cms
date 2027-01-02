<script setup>
import { RouterLink, useRoute } from "vue-router";
import { useScroll } from "@vueuse/core";
import { onMounted, ref, watch, computed } from "vue";
import { useSessionStore } from "@/stores/session";
import { useMusicBadges } from "@/stores/musicBadges";
import { calendarYear, excelUrl } from "@/composables/useCalendarYear";

const route = useRoute();
const session = useSessionStore();
// Music pages' "new update" counts (the music header keeps them fresh).
const badges = useMusicBadges();
const badgeOf = (to) => (to.startsWith("/music/") && session.hasMusicAccess ? badges.count(to) : 0);
const scrollArea = ref(null);
const isVisible = ref(true); // start visible so they aren't confused

onMounted(() => {
  scrollArea.value = document.getElementById("main-scroll-area");
});

const { y, directions } = useScroll(scrollArea);

watch(() => directions.bottom, (val) => {
  // User swiping upward (scrolling down to bottom) -> show nav
  if (val) isVisible.value = true;
});

watch(() => directions.top, (val) => {
  // User swiping downward (scrolling up to top) -> hide nav
  if (val) isVisible.value = false;
});

watch(y, (val) => {
  // Always show if near the top so they aren't trapped
  if (val < 50) isVisible.value = true;
});

const isMusic = computed(() => route.path.startsWith("/music"));

// Every page this user can open, then ordered for where they are: on music
// pages the music items lead (as on the schedule), elsewhere finance does.
const allItems = computed(() => {
  if (session.isMemberOnly) {
    return [
      { label: "My slots", to: "/music/me", icon: "calendar", group: "music" },
      { label: "Away", to: "/music/availability", icon: "away", group: "music" },
      { label: "Songs", to: "/music/songs", icon: "songs", group: "music" },
      { label: "Events", to: "/calendar", icon: "star", group: "planning" },
      { label: "Profile", to: "/music/profile", icon: "user", group: "music" },
    ];
  }
  const music = [];
  if (session.hasMusicAccess) {
    if (session.isLeader) music.push({ label: "Lineups", to: "/music/lineup", icon: "music", group: "music" });
    if (!session.isLeader || session.churchMember) music.push({ label: "My slots", to: "/music/me", icon: "calendar", group: "music" });
    if (!session.isLeader) music.push({ label: "Lineups", to: "/music/services", icon: "clipboard", group: "music" });
    music.push({ label: "Songs", to: "/music/songs", icon: "songs", group: "music" });
  }
  const planning = session.hasPlanningAccess
    ? [
        { label: "Calendar", to: "/calendar", icon: "calendar", group: "planning", exclude: "/calendar/log" },
        { label: "GPOA", to: "/gpoa", icon: "clipboard", group: "planning", exclude: ["/gpoa/regular", "/gpoa/report"] },
        { label: "Regular", to: "/gpoa/regular", icon: "repeat", group: "planning" },
        { label: "Budget", to: "/gpoa/report", icon: "chart", group: "planning" },
        ...(session.isPlanningAdmin ? [{ label: "Calendar changes", to: "/calendar/log", icon: "clipboard", group: "planning" }] : []),
      ]
    : [{ label: "Events", to: "/calendar", icon: "star", group: "planning" }]; // every account can read the calendar
  const finance = session.hasFinanceAccess
    ? [
        { label: "Collections", to: "/collections", icon: "inbox", group: "finance" },
        { label: "Disbursements", to: "/disbursements", icon: "wallet", group: "finance" },
        { label: "White Gift", to: "/white-gift", icon: "gift", group: "finance" },
        { label: "Templates", to: "/templates", icon: "layers", group: "finance" },
        { label: "Finance Report", to: "/finance-report", icon: "chart", group: "finance" },
        ...(session.isAdmin ? [{ label: "Envelope requests", to: "/envelope-requests", icon: "inbox", group: "finance" }] : []),
      ]
    : [];
  const donations = session.hasDonationAccess ? [{ label: "Donations", to: "/donations", icon: "gift", group: "donations" }] : [];
  if (isMusic.value) {
    // Templates first: it's the finance page used most alongside scheduling.
    const tpl = finance.filter((i) => i.to === "/templates");
    return [...music, ...planning, ...tpl, ...finance.filter((i) => i.to !== "/templates"), ...donations];
  }
  return [...finance, ...donations, ...planning, ...music];
});

const MAX = 5;
// Downloads are not pages, so they are only listed under More.
const downloads = computed(() =>
  session.hasPlanningAccess ? [{ label: `Calendar ${calendarYear.value} (Excel)`, href: excelUrl(calendarYear.value), icon: "calendar" }] : []);
const fits = computed(() => allItems.value.length <= MAX && !downloads.value.length);
const navItems = computed(() => (fits.value ? allItems.value : allItems.value.slice(0, MAX - 1)));
const moreItems = computed(() => (fits.value ? [] : [...allItems.value.slice(MAX - 1), ...downloads.value]));
const moreOpen = ref(false);
const moreActive = computed(() => moreItems.value.some((i) => isActive(i.to, i.exclude)));
watch(() => route.path, () => (moreOpen.value = false));

function isActive(path, exclude) {
  if (!path) return false;
  if ([].concat(exclude || []).some((ex) => route.path === ex || route.path.startsWith(ex + "/"))) return false;
  return route.path === path || route.path.startsWith(path + "/");
}
const activeText = computed(() => (isMusic.value ? "text-[#A91038]" : "text-brand-600"));
const activeDot = computed(() => (isMusic.value ? "bg-[#A91038]" : "bg-brand-600"));

const ICONS = {
  inbox: "M2.25 13.5h3.86a2.25 2.25 0 0 1 2.012 1.244l.256.512a2.25 2.25 0 0 0 2.013 1.244h3.218a2.25 2.25 0 0 0 2.013-1.244l.256-.512a2.25 2.25 0 0 1 2.013-1.244h3.859m-19.5.338V18a2.25 2.25 0 0 0 2.25 2.25h15A2.25 2.25 0 0 0 21.75 18v-4.162c0-.224-.034-.447-.1-.661l-2.074-6.742a2.25 2.25 0 0 0-2.15-1.588H6.574a2.25 2.25 0 0 0-2.15 1.588l-2.075 6.742a2.25 2.25 0 0 0-.1.661Z",
  wallet: "M21 12a2.25 2.25 0 0 0-2.25-2.25H15a3 3 0 1 1-6 0H5.25A2.25 2.25 0 0 0 3 12m18 0v6a2.25 2.25 0 0 1-2.25 2.25H5.25A2.25 2.25 0 0 1 3 18v-6m18 0V9M3 12V9m18 0a2.25 2.25 0 0 0-2.25-2.25H5.25A2.25 2.25 0 0 0 3 9m18 0V6a2.25 2.25 0 0 0-2.25-2.25H5.25A2.25 2.25 0 0 0 3 6v3",
  layers: "M6.429 9.75 2.25 12l4.179 2.25m0-4.5 5.571 3 5.571-3m-11.142 0L2.25 7.5 12 2.25l9.75 5.25-4.179 2.25m0 0L21.75 12l-4.179 2.25m0 0 4.179 2.25L12 21.75 2.25 16.5l4.179-2.25m11.142 0-5.571 3-5.571-3",
  music: "M9 9l10.5-3m0 6.553v3.75a2.25 2.25 0 0 1-1.632 2.163l-1.32.377a1.803 1.803 0 1 1-.99-3.467l2.31-.66a2.25 2.25 0 0 0 1.632-2.163zm0 0V2.25L9 5.25v10.303m0 0v3.75a2.25 2.25 0 0 1-1.632 2.163l-1.32.377a1.803 1.803 0 0 1-.99-3.467l2.31-.66A2.25 2.25 0 0 0 9 15.553z",
  gift: "M21 11.25v8.25a1.5 1.5 0 0 1-1.5 1.5H4.5a1.5 1.5 0 0 1-1.5-1.5v-8.25M12 4.875A2.625 2.625 0 1 0 9.375 7.5H12m0-2.625V7.5m0-2.625A2.625 2.625 0 1 1 14.625 7.5H12m0 0V21m-8.625-9.75h18c.621 0 1.125-.504 1.125-1.125v-1.5c0-.621-.504-1.125-1.125-1.125h-18c-.621 0-1.125.504-1.125 1.125v1.5c0 .621.504 1.125 1.125 1.125Z",
  calendar: "M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25m-18 0A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75m-18 0v-7.5A2.25 2.25 0 0 1 5.25 9h13.5A2.25 2.25 0 0 1 21 11.25v7.5",
  user: "M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.5 20.25a7.5 7.5 0 0 1 15 0v.75a.75.75 0 0 1-.75.75H5.25a.75.75 0 0 1-.75-.75v-.75Z",
  away: "M21.752 15.002A9.72 9.72 0 0 1 18 15.75c-5.385 0-9.75-4.365-9.75-9.75 0-1.33.266-2.597.748-3.752A9.753 9.753 0 0 0 3 11.25C3 16.635 7.365 21 12.75 21a9.753 9.753 0 0 0 9.002-5.998Z",
  more: "M6.75 12a.75.75 0 1 1-1.5 0 .75.75 0 0 1 1.5 0ZM12.75 12a.75.75 0 1 1-1.5 0 .75.75 0 0 1 1.5 0ZM18.75 12a.75.75 0 1 1-1.5 0 .75.75 0 0 1 1.5 0Z",
};
ICONS.star = "M11.48 3.499a.562.562 0 0 1 1.04 0l2.125 5.111a.563.563 0 0 0 .475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 0 0-.182.557l1.285 5.385a.562.562 0 0 1-.84.61l-4.725-2.885a.562.562 0 0 0-.586 0L6.982 20.54a.562.562 0 0 1-.84-.61l1.285-5.386a.562.562 0 0 0-.182-.557l-4.204-3.602a.562.562 0 0 1 .321-.988l5.518-.442a.563.563 0 0 0 .475-.345L11.48 3.5Z";
ICONS.songs = ICONS.music;
ICONS.clipboard = "M9 12h3.75M9 15h3.75M9 18h3.75m3 .75H18a2.25 2.25 0 0 0 2.25-2.25V6.108c0-1.135-.845-2.098-1.976-2.192a48.424 48.424 0 0 0-1.123-.08m-5.801 0c-.065.21-.1.433-.1.664 0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75 2.25 2.25 0 0 0-.1-.664m-5.8 0A2.251 2.251 0 0 1 13.5 2.25H15c1.012 0 1.867.668 2.15 1.586m-5.8 0c-.376.023-.75.05-1.124.08C9.095 4.01 8.25 4.973 8.25 6.108V8.25m0 0H4.875c-.621 0-1.125.504-1.125 1.125v11.25c0 .621.504 1.125 1.125 1.125h9.75c.621 0 1.125-.504 1.125-1.125V9.375c0-.621-.504-1.125-1.125-1.125H8.25Z";
ICONS.repeat = "M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99";
ICONS.chart = "M3 13.125C3 12.504 3.504 12 4.125 12h2.25c.621 0 1.125.504 1.125 1.125v6.75C7.5 20.496 6.996 21 6.375 21h-2.25A1.125 1.125 0 0 1 3 19.875v-6.75ZM9.75 8.625c0-.621.504-1.125 1.125-1.125h2.25c.621 0 1.125.504 1.125 1.125v11.25c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V8.625ZM16.5 4.125c0-.621.504-1.125 1.125-1.125h2.25C20.496 3 21 3.504 21 4.125v15.75c0 .621-.504 1.125-1.125 1.125h-2.25a1.125 1.125 0 0 1-1.125-1.125V4.125Z";
</script>

<template>
  <nav
    v-if="navItems.length"
    class="fixed bottom-0 inset-x-0 z-[40] border-t border-[#E7E2D8] bg-white/95 backdrop-blur safe-bottom transition-transform duration-300 ease-in-out"
    :class="isVisible || moreOpen ? 'translate-y-0' : 'translate-y-full'"
    aria-label="Main"
  >
    <div class="mx-auto flex h-16 max-w-lg items-stretch justify-around px-2">
      <RouterLink
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="relative flex flex-1 flex-col items-center justify-center gap-1 transition-colors"
        :class="isActive(item.to, item.exclude) ? activeText : 'text-stone-400 active:text-stone-600'"
        :aria-current="isActive(item.to, item.exclude) ? 'page' : undefined"
      >
        <svg class="h-6 w-6" fill="none" stroke="currentColor" viewBox="0 0 24 24" :stroke-width="isActive(item.to, item.exclude) ? 1.9 : 1.5">
          <path stroke-linecap="round" stroke-linejoin="round" :d="ICONS[item.icon]" />
        </svg>
        <span class="text-[11px] leading-none" :class="isActive(item.to, item.exclude) ? 'font-bold' : 'font-medium'">{{ item.label }}</span>
        <span v-if="isActive(item.to, item.exclude)" class="absolute top-0 h-[3px] w-8 rounded-b-full" :class="activeDot" />
        <span v-if="badgeOf(item.to) && !isActive(item.to, item.exclude)" class="absolute left-1/2 top-1.5 ml-1.5 inline-flex min-w-[18px] items-center justify-center rounded-full bg-rose-600 px-1.5 text-[10px] font-bold leading-[18px] text-white">{{ badgeOf(item.to) > 9 ? "9+" : badgeOf(item.to) }}</span>
      </RouterLink>
      <button
        v-if="moreItems.length"
        class="relative flex flex-1 flex-col items-center justify-center gap-1 transition-colors"
        :class="moreActive || moreOpen ? activeText : 'text-stone-400 active:text-stone-600'"
        :aria-expanded="moreOpen"
        aria-haspopup="menu"
        @click="moreOpen = !moreOpen"
      >
        <svg class="h-6 w-6" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.8">
          <path stroke-linecap="round" stroke-linejoin="round" :d="ICONS.more" />
        </svg>
        <span class="text-[11px] leading-none" :class="moreActive ? 'font-bold' : 'font-medium'">More</span>
        <span v-if="moreActive" class="absolute top-0 h-[3px] w-8 rounded-b-full" :class="activeDot" />
      </button>
    </div>
  </nav>

  <!-- More: the rest of the pages, as a sheet above the bar -->
  <Teleport to="body">
    <Transition name="more-sheet">
      <div v-if="moreOpen" class="fixed inset-0 z-[39]" @click="moreOpen = false">
        <div class="absolute inset-0 bg-stone-950/30" />
        <div
          class="more-panel absolute inset-x-0 bottom-16 rounded-t-3xl bg-white px-3 pb-3 pt-2 shadow-2xl safe-bottom"
          role="menu"
          @click.stop
        >
          <div class="mx-auto mb-2 h-1 w-10 rounded-full bg-stone-200" />
          <p class="px-3 pb-1 text-[11px] font-bold uppercase tracking-[0.14em] text-stone-400">More</p>
          <component
            :is="item.href ? 'a' : RouterLink"
            v-for="item in moreItems"
            :key="item.to || item.href"
            v-bind="item.href ? { href: item.href } : { to: item.to }"
            role="menuitem"
            class="flex min-h-[48px] items-center gap-3 rounded-2xl px-3 transition hover:bg-stone-50"
            :class="isActive(item.to, item.exclude) ? 'bg-stone-50 ' + activeText : 'text-stone-700'"
          >
            <span class="flex h-9 w-9 items-center justify-center rounded-xl bg-[#F7F5F0]">
              <svg class="h-5 w-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" stroke-width="1.6"><path stroke-linecap="round" stroke-linejoin="round" :d="ICONS[item.icon]" /></svg>
            </span>
            <span class="text-sm font-semibold">{{ item.label }}</span>
          </component>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.more-sheet-enter-active, .more-sheet-leave-active { transition: opacity 0.2s ease; }
.more-sheet-enter-active .more-panel, .more-sheet-leave-active .more-panel { transition: transform 0.24s cubic-bezier(0.16, 1, 0.3, 1); }
.more-sheet-enter-from, .more-sheet-leave-to { opacity: 0; }
.more-sheet-enter-from .more-panel, .more-sheet-leave-to .more-panel { transform: translateY(24px); }
</style>
