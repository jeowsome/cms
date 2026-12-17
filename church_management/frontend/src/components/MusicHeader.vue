<script setup>
/**
 * Top of every music team page: title, workspace switch (My schedule / Leader)
 * for leaders, the section tabs, the notification bell and quick availability.
 * Page-specific actions go in the default slot.
 */
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useSessionStore } from "@/stores/session";
import NotificationsDrawer from "@/components/music/NotificationsDrawer.vue";
import QuickAvailability from "@/components/music/QuickAvailability.vue";
import MusicToasts from "@/components/music/MusicToasts.vue";

defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: "" },
});

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const quickAvail = ref(false);

const MEMBER_PATHS = ["/music/me", "/music/availability", "/music/rhythm", "/music/profile"];
const LEADER_PATHS = ["/music/lineup", "/music/rotation", "/music/team", "/music/registrations", "/music/notify"];
const WS_KEY = "cm-music-workspace";

const canLead = computed(() => session.isWorshipLeader);

const workspace = computed(() => {
  if (!canLead.value) return "member";
  if (MEMBER_PATHS.some((p) => route.path.startsWith(p))) return "member";
  if (LEADER_PATHS.some((p) => route.path.startsWith(p))) return "leader";
  try {
    return sessionStorage.getItem(WS_KEY) || "leader";
  } catch {
    return "leader";
  }
});

function switchTo(ws) {
  try {
    sessionStorage.setItem(WS_KEY, ws);
  } catch {}
  router.push(ws === "leader" ? "/music/lineup" : "/music/me");
}

const tabs = computed(() => {
  if (workspace.value === "member") {
    return [
      { label: "My schedule", to: "/music/me" },
      { label: "Availability", to: "/music/availability" },
      { label: "Serving rhythm", to: "/music/rhythm" },
      { label: "Songs", to: "/music/songs" },
      { label: "Profile", to: "/music/profile" },
    ];
  }
  const t = [{ label: "Lineups", to: "/music/lineup" }];
  if (session.isLeader) t.push({ label: "Rotation", to: "/music/rotation" });
  t.push({ label: "Team & KPIs", to: "/music/team" });
  t.push({ label: "Songs", to: "/music/songs" });
  if (session.isLeader) t.push({ label: "Sign-ups", to: "/music/registrations" });
  if (session.isLeader) t.push({ label: "Announce", to: "/music/notify" });
  return t;
});

function isActive(to) {
  return route.path === to || route.path.startsWith(to + "/");
}
</script>

<template>
  <header class="sticky top-0 z-30 border-b border-stone-200/80 bg-white/90 backdrop-blur-md">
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

      <div
        v-if="canLead"
        class="hidden rounded-xl bg-stone-100 p-1 text-xs font-bold sm:flex"
        role="tablist"
        aria-label="Workspace"
      >
        <button
          role="tab"
          class="rounded-lg px-3 py-1.5 transition"
          :aria-selected="workspace === 'member'"
          :class="workspace === 'member' ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500 hover:text-stone-800'"
          @click="switchTo('member')"
        >Me</button>
        <button
          role="tab"
          class="rounded-lg px-3 py-1.5 transition"
          :aria-selected="workspace === 'leader'"
          :class="workspace === 'leader' ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500 hover:text-stone-800'"
          @click="switchTo('leader')"
        >Leader</button>
      </div>

      <button
        v-if="session.churchMember"
        class="hidden h-10 items-center gap-1.5 rounded-xl px-3 text-xs font-semibold text-stone-600 transition hover:bg-stone-100 hover:text-stone-900 lg:flex"
        title="Mark dates you can't serve"
        @click="quickAvail = true"
      >
        <svg class="h-[18px] w-[18px]" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25m-18 0A2.25 2.25 0 0 0 5.25 21h13.5A2.25 2.25 0 0 0 21 18.75m-18 0v-7.5A2.25 2.25 0 0 1 5.25 9h13.5A2.25 2.25 0 0 1 21 11.25v7.5m-9-6h.008v.008H12v-.008ZM12 15h.008v.008H12V15Zm0 2.25h.008v.008H12v-.008ZM9.75 15h.008v.008H9.75V15Zm0 2.25h.008v.008H9.75v-.008ZM7.5 15h.008v.008H7.5V15Zm0 2.25h.008v.008H7.5v-.008Zm6.75-4.5h.008v.008h-.008v-.008Zm0 2.25h.008v.008h-.008V15Zm0 2.25h.008v.008h-.008v-.008Zm2.25-4.5h.008v.008H16.5v-.008Zm0 2.25h.008v.008H16.5V15Z" /></svg>
        I'm away
      </button>
      <NotificationsDrawer />
    </div>

    <div v-if="$slots.default" class="flex items-center gap-2 overflow-x-auto px-4 pt-2 scrollbar-hide md:hidden"><slot /></div>

    <nav class="mt-2 flex items-center gap-1 overflow-x-auto px-3 scrollbar-hide md:px-5" aria-label="Music team sections">
      <button
        v-if="canLead"
        class="mr-1 shrink-0 rounded-lg bg-stone-100 px-2.5 py-1.5 text-[11px] font-bold text-stone-600 sm:hidden"
        @click="switchTo(workspace === 'leader' ? 'member' : 'leader')"
      >{{ workspace === "leader" ? "Leader" : "Me" }} ⇄</button>
      <RouterLink
        v-for="t in tabs"
        :key="t.to"
        :to="t.to"
        class="relative shrink-0 rounded-t-lg px-3 pb-2.5 pt-1.5 text-[13px] font-semibold transition-colors"
        :class="isActive(t.to) ? 'text-rose-800' : 'text-stone-500 hover:text-stone-900'"
      >
        {{ t.label }}
        <span v-if="isActive(t.to)" class="absolute inset-x-2 bottom-0 h-[3px] rounded-full bg-rose-700" />
      </RouterLink>
      <button
        v-if="session.churchMember"
        class="ml-auto shrink-0 rounded-lg px-2.5 pb-2.5 pt-1.5 text-[12px] font-semibold text-rose-700 lg:hidden"
        @click="quickAvail = true"
      >I'm away</button>
    </nav>
  </header>

  <QuickAvailability
    v-if="quickAvail && session.churchMember"
    :member="session.churchMember"
    @close="quickAvail = false"
  />
  <MusicToasts />
</template>
