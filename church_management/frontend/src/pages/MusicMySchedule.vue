<script>
// What was open before a song was opened from here, to come back to it.
let resume = null; // { month, opened, filter }
</script>

<script setup>
/** Member workspace: my upcoming slots with accept / swap / decline, songs and lineup. */
import StageLights from "@/components/StageLights.vue";
import PushPromo from "@/components/music/PushPromo.vue";
import TeamActivities from "@/components/music/TeamActivities.vue";
import { computed, nextTick, onMounted, reactive, ref, watch } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { useSessionStore } from "@/stores/session";
import { toast, toastError } from "@/composables/useMusicToasts";
import { daysUntil, fmtDate, fmtTime, relDays, tenure, fmtPractice, firstNameOf, rolesText } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import InfoTip from "@/components/music/InfoTip.vue";
import MemberServiceCard from "@/components/music/MemberServiceCard.vue";
import ServiceRow from "@/components/music/ServiceRow.vue";
import DeclineSheet from "@/components/music/DeclineSheet.vue";
import SwapSheet from "@/components/music/SwapSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";
import SundaySheet from "@/components/music/SundaySheet.vue";
import AcceptSheet from "@/components/music/AcceptSheet.vue";
import { calendarState, leftoverEvents, toSaved } from "@/utils/phoneCalendar";
import AddToCalendarSheet from "@/components/music/AddToCalendarSheet.vue";

const API = "church_management.api.music_schedule.";
const CALENDAR_API = "church_management.api.music_calendar.";
const session = useSessionStore();
const data = ref(null);
const loading = ref(true);
const busy = reactive({});
const declining = ref(null);
const swapping = ref(null);
const received = ref([]);
const managing = ref(null); // { date, tab, service }
const choosing = ref(false); // the "which slots to accept" sheet
const toCalendar = ref(null); // the services to put in the phone calendar
const saved = ref(null); // what is in it already; null = not known, so nothing is tracked
const back = resume;
resume = null;
const filter = ref(back?.filter || "all"); // all | waiting | leading
const openForMe = ref(0); // open spots on any lineup this member can take
const sent = ref([]);

const member = computed(() => data.value?.member);
const stats = computed(() => data.value?.stats || {});
const services = computed(() => data.value?.services || []);
const ledRecent = computed(() => data.value?.led_recent || []);
const waiting = computed(() => services.value.filter((s) => s.status === "assigned"));
const notInCalendar = computed(() =>
  services.value.filter((s) => s.status === "accepted" && calendarState(s, saved.value).state !== "added"),
);
const leftovers = computed(() => leftoverEvents(services.value, saved.value));
const next = computed(() => services.value[0] || null);
const leading = computed(() => services.value.filter((s) => s.leading));
// A month at a time, so the page stays short however many months are out. The
// Waiting and Leading filters look through every month.
const monthOf = (s) => s.date.slice(0, 7);
const months = computed(() => {
  const thisYear = String(new Date().getFullYear());
  const out = new Map();
  for (const s of services.value) {
    const id = monthOf(s);
    if (!out.has(id)) {
      const named = id.startsWith(thisYear) ? { month: "short" } : { month: "short", year: "numeric" };
      out.set(id, { id, label: fmtDate(s.date, named), long: fmtDate(s.date, { month: "long", year: "numeric" }), n: 0, waiting: 0 });
    }
    const m = out.get(id);
    m.n += 1;
    if (s.status === "assigned") m.waiting += 1;
  }
  return [...out.values()];
});
const picked = ref(back?.month || null);
// A month whose last service is over (or handed on) gives way to the next one.
const month = computed(() => (months.value.some((m) => m.id === picked.value) ? picked.value : months.value[0]?.id));
const shown = computed(() =>
  filter.value === "waiting" ? waiting.value : filter.value === "leading" ? leading.value : services.value.filter((s) => monthOf(s) === month.value),
);
const FILTERS = computed(() => [
  { id: "waiting", label: "Waiting", n: waiting.value.length },
  { id: "leading", label: "Leading", n: leading.value.length },
].filter((f) => f.n));
function setFilter(id) {
  filter.value = filter.value === id ? "all" : id;
}
function showMonth(id) {
  filter.value = "all";
  picked.value = id;
}
// Nothing left to answer: back to the month.
watch(() => shown.value.length, (n) => { if (!n) filter.value = "all"; });

// One card open at a time: the next service on arrival, then whatever is tapped.
const opened = ref(back ? back.opened : null); // null = not chosen yet, "" = all closed
watch(services, (list) => {
  const known = [...list, ...ledRecent.value].some((s) => s.row_name === opened.value);
  if (opened.value === null || (opened.value && !known)) opened.value = list[0]?.row_name || "";
});
async function openCard(s) {
  opened.value = s.row_name;
  await nextTick();
  scrollToId("svc-" + s.row_name); // the card that closed above it would otherwise push it out of view
}
function scrollToId(id) {
  const el = document.getElementById(id);
  if (!el) return;
  // The page scrolls inside the app shell, under a sticky music header.
  const box = document.getElementById("main-scroll-area") || document.scrollingElement;
  const header = document.querySelector("header.sticky")?.getBoundingClientRect().bottom || 0;
  const top = el.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - header - 12;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  box.scrollTo({ top: Math.max(0, top), behavior: still ? "auto" : "smooth" });
}
onBeforeRouteLeave((to) => {
  const song = to.path.startsWith("/music/setlist/") || to.path.startsWith("/music/songs/");
  resume = song ? { month: month.value, opened: opened.value, filter: filter.value } : null;
});

const activities = ref([]);
const soonActivity = computed(() => activities.value.find((a) => daysUntil(a.start_date) <= 7));
const since = computed(() => tenure(member.value?.since));
const QUICK = [
  { label: "Skills & availability", hint: "Roles you play, dates you're away", to: "/music/availability" },
  { label: "Serving rhythm", hint: "Recent services and rest", to: "/music/rhythm" },
  { label: "Song library", hint: "Charts and setlists", to: "/music/songs" },
];

const firstName = computed(() => firstNameOf(member.value?.full_name));

async function load() {
  if (!session.ready) await session.refresh();
  try {
    data.value = await call(API + "get_my_dashboard");
    // A card waits for an answer while its main slot or any extra duty does.
    for (const s of data.value?.services || []) {
      if ((s.extras || []).some((x) => x.status === "assigned")) s.status = "assigned";
    }
    if (data.value?.member) {
      const [r, s, c] = await Promise.all([
        call("church_management.api.music_team.list_swap_requests", { direction: "received", status: "pending" }),
        call("church_management.api.music_team.list_swap_requests", { direction: "sent", status: "pending" }),
        call(CALENDAR_API + "get_my_calendar").catch(() => null), // the schedule still works without it
      ]);
      received.value = r || [];
      sent.value = s || [];
      saved.value = c;
    }
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
async function loadOpenSpots() {
  if (session.isLeader) return; // leaders fill spots on their own lineup page
  try {
    openForMe.value = (await call("church_management.api.music_lineups.get_lineups"))?.open_for_me || 0;
  } catch {
    openForMe.value = 0;
  }
}
onMounted(async () => {
  await load();
  if (back?.opened) {
    await nextTick();
    scrollToId("svc-" + back.opened);
  }
  loadOpenSpots();
});

let timer = null;
useRealtime("music_team_event", () => {
  clearTimeout(timer);
  timer = setTimeout(() => load().then(loadOpenSpots), 400);
});

// A card's rows: the main slot plus any extra duty (Devotion, Laptop) that day.
const rowsOf = (s) => [s.row_name, ...(s.extras || []).map((x) => x.row_name)];

async function accept(s, quiet = false) {
  busy[s.row_name] = true;
  try {
    await call(API + "confirm_slots", { row_names: JSON.stringify(rowsOf(s)) });
    s.status = "accepted";
    (s.extras || []).forEach((x) => (x.status = "accepted"));
    if (!quiet) {
      toast({
        title: "See you there!",
        body: `${s.role} · ${fmtDate(s.date)} ${s.service}`,
        action: { label: "Undo", run: () => undo(s) },
      });
    }
  } catch (e) {
    toastError(e);
  } finally {
    busy[s.row_name] = false;
  }
}

async function undo(s) {
  busy[s.row_name] = true;
  try {
    for (const row_name of rowsOf(s)) await call(API + "unconfirm_assignment", { row_name });
    s.status = "assigned";
    (s.extras || []).forEach((x) => (x.status = "assigned"));
    toast({ title: "Marked as waiting again", tone: "info" });
  } catch (e) {
    toastError(e);
  } finally {
    busy[s.row_name] = false;
  }
}

// Events the member just put in their phone calendar, or says they deleted from it.
async function saveCalendar(events, removed = []) {
  if (!saved.value) return;
  try {
    saved.value = await call(CALENDAR_API + "save_my_calendar", {
      added: JSON.stringify(toSaved(events)),
      removed: JSON.stringify(removed),
    });
  } catch (e) {
    toastError(e);
  }
}

// One waiting slot: accept straight away (with Undo). Several: choose which.
function rsvp() {
  if (waiting.value.length === 1) accept(waiting.value[0]);
  else choosing.value = true;
}
function accepted(list) {
  for (const s of list) {
    s.status = "accepted";
    (s.extras || []).forEach((x) => (x.status = "accepted"));
  }
  toast({ title: `Accepted ${list.length} slot${list.length > 1 ? "s" : ""}`, body: "Thank you for serving!" });
}

async function respondSwap(r, response) {
  try {
    await call("church_management.api.music_team.respond_swap", { name: r.name, response });
    toast(response === "accept" ? { title: "Swap accepted", body: "The slot is yours and marked as accepted." } : { title: "Swap declined", tone: "info" });
    load();
  } catch (e) {
    toastError(e);
  }
}

async function cancelSwap(r) {
  try {
    await call("church_management.api.music_team.cancel_swap", { name: r.name });
    toast({ title: "Swap request cancelled", tone: "info" });
    load();
  } catch (e) {
    toastError(e);
  }
}

const restTone = computed(() => (stats.value.needs_rest ? "amber" : "emerald"));
</script>

<template>
  <div class="min-h-full bg-[#F7F5F0]">
    <MusicHeader title="My schedule" :subtitle="member ? `${services.length} upcoming slot${services.length === 1 ? '' : 's'}` : ''" />

    <!-- Before the loading / not linked / schedule chain: a block between a
         v-if and its v-else would break the pairing. -->
    <div v-if="!loading && member" class="mx-auto max-w-5xl px-4 pt-4 md:px-6 md:pt-6 lg:max-w-7xl empty:hidden">
      <PushPromo />
    </div>

    <!-- Loading -->
    <div v-if="loading" class="mx-auto max-w-5xl space-y-4 p-4 md:p-6 lg:max-w-7xl">
      <Skeleton class="h-40 rounded-3xl" />
      <div class="grid grid-cols-2 gap-3 md:grid-cols-4"><Skeleton v-for="i in 4" :key="i" class="h-24 rounded-2xl" /></div>
      <Skeleton v-for="i in 2" :key="'c' + i" class="h-56 rounded-3xl" />
    </div>

    <!-- Not linked -->
    <div v-else-if="!member" class="mx-auto max-w-lg p-6">
      <div class="rounded-3xl bg-white p-8 text-center shadow-sm ring-1 ring-stone-200">
        <p class="font-display text-lg font-bold text-stone-900">Your account isn't linked yet</p>
        <p class="mt-2 text-sm text-stone-600">
          Ask a music team leader to link your login to your music team record. Once linked, your slots, songs and lineup show up here.
        </p>
      </div>
    </div>

    <!--
      Phones: one column, schedule first (hero, swaps, services, then activities
      and stats). Laptops and up: the hero and services on the left, a sticky
      column on the right with activities, stats and quick links.
    -->
    <div v-else class="mx-auto grid max-w-5xl grid-cols-1 gap-4 p-4 pb-24 md:gap-5 md:p-6 lg:max-w-7xl lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start lg:gap-6 lg:pb-10">
      <!-- Hero -->
      <section class="lg:col-start-1 lg:row-start-1 relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#A91038] via-[#8a0d2e] to-[#3b0716] p-4 text-white shadow-lg shadow-rose-900/20 md:p-6">
        <StageLights :service="next?.service || 'Morning'">
          <div class="absolute -right-14 -top-14 h-44 w-44 rounded-full bg-white/10" />
        </StageLights>
        <div class="relative">
          <div class="flex items-center justify-between gap-2">
            <p class="text-sm font-medium text-rose-100">Hi {{ firstName }},</p>
            <span v-if="next" class="rounded-full bg-[#3b0716]/60 px-2.5 py-1 text-[10px] font-bold uppercase tracking-[0.14em] text-white ring-1 ring-white/30">
              Next up · {{ relDays(next.date) }}
            </span>
          </div>
          <template v-if="next">
            <p class="mt-2 font-display text-[26px] font-extrabold leading-tight md:text-4xl">{{ fmtDate(next.date, { weekday: "long", month: "long", day: "numeric" }) }}</p>
            <p class="mt-1 flex flex-wrap items-center gap-x-1.5 text-sm text-rose-100">
              <span>{{ next.service }} worship</span>
              <span><span class="opacity-60">· </span>{{ fmtTime(next.time) }}</span>
              <span class="inline-flex items-center gap-1 font-bold text-white">
                <span class="hidden font-normal text-rose-100 opacity-60 sm:inline">·</span>
                <svg v-if="next.leading" class="h-3.5 w-3.5" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9L12 2.5z" /></svg>
                Assigned: {{ rolesText(next) }}
              </span>
            </p>
            <p v-if="next.practice_datetime" class="mt-1.5 flex items-center gap-1.5 text-[13px] text-rose-200">
              <svg class="h-3.5 w-3.5 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>
              <span>Practice {{ fmtPractice(next.practice_datetime) }}<template v-if="next.practice_location"> · {{ next.practice_location }}</template></span>
            </p>
          </template>
          <template v-else>
            <p class="mt-2 font-display text-2xl font-bold">No upcoming slots</p>
            <p class="mt-1 text-sm text-rose-100">Enjoy the rest — keep your availability up to date so the next rotation fits you.</p>
          </template>

          <div v-if="services.length" class="mt-3 flex min-h-[48px] items-center justify-between gap-3 rounded-2xl bg-black/20 px-3 py-2 ring-1 ring-white/10">
            <template v-if="waiting.length">
              <span class="flex min-w-0 items-center gap-2 text-[13px] font-semibold">
                <span class="h-2 w-2 shrink-0 rounded-full bg-[#F59E0B]" />
                <span class="truncate">{{ waiting.length }} slot{{ waiting.length > 1 ? "s" : "" }} awaiting RSVP</span>
              </span>
              <button class="min-h-[36px] shrink-0 whitespace-nowrap rounded-full bg-white px-4 text-sm font-bold text-[#A91038] hover:bg-rose-50" @click="rsvp">
                {{ waiting.length === 1 ? "Accept" : "Review" }}
              </button>
            </template>
            <span v-else class="flex items-center gap-2 text-sm font-semibold">
              <svg class="h-4 w-4 text-emerald-300" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
              All caught up
            </span>
          </div>
        </div>
      </section>

      <!-- Main column: swaps, services, services led -->
      <div class="min-w-0 space-y-4 md:space-y-5 lg:col-start-1 lg:row-start-2">
      <!-- Swap requests -->
      <section v-if="received.length || sent.length" class="space-y-2">
        <div v-for="r in received" :key="r.name" class="flex flex-col gap-3 rounded-2xl bg-sky-50 p-4 ring-1 ring-sky-200 sm:flex-row sm:items-center">
          <MusicAvatar :id="r.from_member" :name="r.from_member_name" :src="r.from_image || ''" :size="40" />
          <div class="min-w-0 flex-1">
            <p class="text-sm font-semibold text-stone-900">{{ r.from_member_name }} asks you to take their slot</p>
            <p class="text-[13px] text-stone-600">{{ r.music_role }} · {{ fmtDate(r.sunday_date) }} {{ r.service_time }}<template v-if="r.reason"> · “{{ r.reason }}”</template></p>
            <p v-if="r.comes_with?.length" class="text-[13px] font-semibold text-sky-800">Comes with {{ r.comes_with.join(" and ") }}</p>
          </div>
          <div class="flex gap-2">
            <button class="rounded-xl bg-sky-700 px-4 py-2 text-sm font-bold text-white hover:bg-sky-800" @click="respondSwap(r, 'accept')">Take it</button>
            <button class="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-stone-700 ring-1 ring-stone-200 hover:bg-stone-50" @click="respondSwap(r, 'reject')">Can't</button>
          </div>
        </div>
        <div v-for="r in sent" :key="r.name" class="flex items-center gap-3 rounded-2xl bg-white p-3 ring-1 ring-stone-200">
          <span class="rounded-lg bg-stone-100 px-2 py-1 text-[11px] font-bold text-stone-600">Pending</span>
          <p class="min-w-0 flex-1 truncate text-sm text-stone-700">Asked <b>{{ r.to_member_name }}</b> to take {{ r.music_role }} · {{ fmtDate(r.sunday_date) }} {{ r.service_time }}</p>
          <button class="text-sm font-semibold text-rose-700 hover:underline" @click="cancelSwap(r)">Cancel</button>
        </div>
      </section>

      <!-- An activity within a week: a reminder above the schedule (phones; the card itself is below) -->
      <button
        v-if="soonActivity"
        class="flex min-h-[48px] w-full items-center gap-2 rounded-2xl bg-amber-50 px-4 py-2 text-left text-sm leading-snug text-amber-900 ring-1 ring-amber-200 lg:hidden"
        @click="scrollToId('team-activities')"
      >
        <span class="min-w-0 flex-1"><b class="font-bold">{{ soonActivity.title }}</b> · {{ fmtDate(soonActivity.start_date) }}<span class="block text-[13px]">{{ soonActivity.my_reply ? `You answered: ${soonActivity.my_reply}` : soonActivity.can_reply ? "Are you going?" : "See the details" }}</span></span>
        <svg class="h-4 w-4 shrink-0" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
      </button>

      <!-- Services: a month at a time, one open and the rest as rows -->
      <section class="space-y-3" aria-label="Upcoming schedule">
        <div v-if="services.length" class="space-y-2.5 pt-1">
          <div class="flex items-center justify-between gap-2">
            <h2 class="shrink-0 text-[11px] font-bold uppercase tracking-[0.14em] text-stone-500">Upcoming</h2>
            <div v-if="FILTERS.length" class="flex gap-1.5" role="group" aria-label="Show only, in every month">
              <button
                v-for="f in FILTERS" :key="f.id"
                class="min-h-[36px] shrink-0 whitespace-nowrap rounded-full px-3 text-xs font-semibold transition"
                :class="filter === f.id ? 'bg-stone-900 text-white' : 'bg-white text-stone-600 ring-1 ring-[#E7E2D8] hover:ring-stone-300'"
                :aria-pressed="filter === f.id"
                @click="setFilter(f.id)"
              >{{ f.label }} ({{ f.n }})<template v-if="filter === f.id"> ✕</template></button>
            </div>
          </div>
          <div class="-mx-4 flex gap-1.5 overflow-x-auto px-4 py-0.5 scrollbar-hide md:mx-0 md:px-0.5" role="group" aria-label="Month">
            <button
              v-for="m in months" :key="m.id"
              class="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-2xl px-4 text-sm font-bold transition"
              :class="filter === 'all' && month === m.id ? 'bg-[#A91038] text-white' : 'bg-white text-stone-700 ring-1 ring-[#E7E2D8] hover:ring-stone-300'"
              :aria-pressed="filter === 'all' && month === m.id"
              :aria-label="`${m.long}, ${m.n} assigned${m.waiting ? `, ${m.waiting} waiting for your answer` : ''}`"
              @click="showMonth(m.id)"
            >
              {{ m.label }} <span class="font-semibold opacity-75">· {{ m.n }}</span>
              <span v-if="m.waiting" class="h-2 w-2 rounded-full bg-[#F59E0B] ring-2" :class="filter === 'all' && month === m.id ? 'ring-[#A91038]' : 'ring-white'" />
            </button>
          </div>
        </div>
        <div v-if="leftovers.length" class="flex items-center gap-3 rounded-2xl bg-amber-50 p-3.5 ring-1 ring-amber-200">
          <div class="min-w-0 flex-1 text-[13px] leading-snug text-amber-900">
            <p class="font-bold">Delete from your phone calendar</p>
            <p>No longer on your schedule:</p>
            <p v-for="e in leftovers" :key="e.id" class="font-semibold">{{ e.label }}</p>
          </div>
          <button class="min-h-[40px] shrink-0 rounded-full bg-amber-800 px-4 text-xs font-bold text-white hover:bg-amber-900" @click="saveCalendar([], leftovers.map((e) => e.id))">I deleted it</button>
        </div>
        <ul class="space-y-2">
          <li v-for="s in shown" :id="'svc-' + s.row_name" :key="s.row_name">
            <MemberServiceCard
              v-if="opened === s.row_name"
              :svc="s"
              :busy="!!busy[s.row_name]"
              :calendar="calendarState(s, saved)"
              @close="opened = ''"
              @accept="accept(s)"
              @decline="declining = s"
              @swap="swapping = s"
              @calendar="toCalendar = [s]"
              @reordered="(list) => (s.setlist = list)"
              @manage="(tab) => (managing = { date: s.date, tab, service: s.service })"
              @decline-extra="(x) => (declining = { row_name: x.row_name, date: s.date, service: s.service, time: s.time, role: x.role, extra: true })"
            />
            <ServiceRow
              v-else
              :svc="s"
              :busy="!!busy[s.row_name]"
              :calendar-changed="s.status === 'accepted' && calendarState(s, saved).state === 'changed'"
              @open="openCard(s)"
              @accept="accept(s)"
            />
          </li>
        </ul>
        <button
          v-if="notInCalendar.length > 1"
          class="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-2xl border border-[#E7E2D8] bg-white px-4 text-sm font-semibold text-stone-800 transition hover:border-rose-200 hover:text-[#A91038]"
          @click="toCalendar = notInCalendar"
        >
          <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25A2.25 2.25 0 0 1 18.75 21H5.25A2.25 2.25 0 0 1 3 18.75ZM12 10.5v6m3-3H9" /></svg>
          Add {{ notInCalendar.length }} accepted slots to calendar
        </button>
        <div v-if="!services.length" class="rounded-3xl border-2 border-dashed border-stone-300 p-10 text-center">
          <p class="font-semibold text-stone-700">Nothing scheduled yet</p>
          <p class="mt-1 text-sm text-stone-500">When the leaders release the next rotation, your slots appear here and you'll get a notification.</p>
        </div>
      </section>

      <!-- Open spots on any lineup that match this member's skills -->
      <RouterLink
        v-if="openForMe" to="/music/services"
        class="flex min-h-[56px] items-center gap-3 rounded-2xl bg-emerald-50 px-4 py-3 ring-1 ring-emerald-200 transition hover:bg-emerald-100"
      >
        <span class="min-w-0 flex-1 text-sm leading-snug text-emerald-900">
          <b class="font-bold">{{ openForMe }} open spot{{ openForMe === 1 ? "" : "s" }} you can fill</b>
          <span class="block text-[13px]">See every lineup and volunteer where the team needs you.</span>
        </span>
        <svg class="h-4 w-4 shrink-0 text-emerald-700" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" /></svg>
      </RouterLink>

      <!-- Services this member led: mark who was late or absent -->
      <section v-if="ledRecent.length" class="space-y-3">
        <div>
          <h2 class="font-display text-lg font-bold text-stone-900">Services you led</h2>
          <p class="text-sm text-stone-500">Mark anyone who came late or was absent. It feeds the team's reliability scores.</p>
        </div>
        <ul class="space-y-2">
          <li v-for="s in ledRecent" :id="'svc-' + s.row_name" :key="'led' + s.row_name">
            <MemberServiceCard
              v-if="opened === s.row_name"
              :svc="s"
              @close="opened = ''"
              @manage="(tab) => (managing = { date: s.date, tab, service: s.service })"
            />
            <ServiceRow v-else :svc="s" @open="openCard(s)" />
          </li>
        </ul>
      </section>
      </div>

      <!-- Right column (below the schedule on phones) -->
      <aside class="space-y-4 lg:sticky lg:top-32 lg:col-start-2 lg:row-span-2 lg:row-start-1">
      <div id="team-activities" class="empty:hidden"><TeamActivities @loaded="(list) => (activities = list)" /></div>

      <!-- Stats -->
      <section class="grid grid-cols-2 gap-2.5 md:grid-cols-4 lg:grid-cols-2">
        <div class="min-h-[84px] rounded-2xl border border-[#E7E2D8] bg-white p-3">
          <p class="text-xs font-semibold text-stone-500">Serving since</p>
          <p class="mt-0.5 font-display text-lg font-bold text-stone-900">{{ since.since }}</p>
          <p class="text-xs text-stone-500">{{ since.length }} · {{ stats.served_total || 0 }} services</p>
        </div>
        <div class="min-h-[84px] rounded-2xl border border-[#E7E2D8] bg-white p-3">
          <p class="text-xs font-semibold text-stone-500">Upcoming slots</p>
          <p class="mt-0.5 font-display text-lg font-bold text-stone-900">{{ services.length }}</p>
          <p class="text-xs font-semibold" :class="waiting.length ? 'text-[#D97706]' : 'text-[#0E9F6E]'">{{ waiting.length ? `${waiting.length} waiting` : "All confirmed" }}</p>
        </div>
        <div class="min-h-[84px] rounded-2xl border border-[#E7E2D8] bg-white p-3">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-stone-500">Reliability</p>
            <InfoTip title="How reliability works" align="right">
              <p>Everyone starts at 100. Over the last 12 months:</p>
              <p>−4 for each declined slot · −5 for arriving late · −15 for a missed service · +2 for each fill-in (up to +10).</p>
              <p>Declining early is always better than not showing up.</p>
            </InfoTip>
          </div>
          <p class="mt-0.5 font-display text-lg font-bold" :class="stats.reliability >= 90 ? 'text-[#0E9F6E]' : stats.reliability >= 75 ? 'text-[#D97706]' : 'text-[#A91038]'">{{ stats.reliability ?? "—" }}%</p>
          <div class="mt-1.5 h-1.5 overflow-hidden rounded-full bg-stone-100"><div class="h-full rounded-full bg-[#0E9F6E]" :style="{ width: (stats.reliability || 0) + '%' }" /></div>
        </div>
        <div class="min-h-[84px] rounded-2xl border p-3" :class="restTone === 'amber' ? 'border-amber-200 bg-amber-50' : 'border-[#E7E2D8] bg-white'">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-stone-500">Rest status</p>
            <InfoTip title="Needs rest" align="right">
              <p>You're flagged when you serve {{ data.threshold }} services in a row, or 5 of your last 6.</p>
              <p>Auto-assign picks rested teammates first, so flagged members get a break.</p>
            </InfoTip>
          </div>
          <p class="mt-0.5 flex items-center gap-1.5 font-display text-lg font-bold" :class="restTone === 'amber' ? 'text-amber-800' : 'text-[#0E9F6E]'">
            <span class="h-2 w-2 rounded-full" :class="restTone === 'amber' ? 'animate-pulse bg-[#D97706]' : 'bg-[#0E9F6E]'" />
            {{ stats.needs_rest ? "Needs rest" : "Fresh" }}
          </p>
          <RouterLink to="/music/rhythm" class="text-xs font-semibold text-stone-500 hover:text-[#A91038]">{{ stats.streak || 0 }} in a row<span class="lg:hidden"> · rhythm</span> →</RouterLink>
        </div>
      </section>

      <!-- Quick links (laptops; phones have the menu and bottom bar) -->
      <nav class="hidden gap-2 lg:grid" aria-label="My music team">
        <RouterLink v-for="l in QUICK" :key="l.to" :to="l.to" class="flex items-center justify-between rounded-2xl border border-[#E7E2D8] bg-white px-4 py-3 text-sm font-semibold text-stone-800 transition hover:border-rose-200 hover:text-[#A91038]">
          <span>{{ l.label }}<span class="block text-xs font-normal text-stone-500">{{ l.hint }}</span></span>
          <svg class="h-4 w-4 text-stone-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" /></svg>
        </RouterLink>
      </nav>
      </aside>
    </div>

    <AcceptSheet
      v-if="choosing"
      :services="waiting"
      @close="choosing = false"
      @done="accepted"
      @swap="(s) => (swapping = s)"
      @decline="(s) => (declining = s)"
    />
    <AddToCalendarSheet
      v-if="toCalendar"
      :services="toCalendar"
      :saved="saved"
      @added="saveCalendar"
      @close="toCalendar = null"
    />
    <SundaySheet v-if="managing" :date="managing.date" :tab="managing.tab" :service="managing.service" @close="managing = null; load()" />
    <DeclineSheet v-if="declining" :item="declining" @close="declining = null" @done="load" @swap="swapping = declining" />
    <SwapSheet v-if="swapping && member" :item="swapping" :member="member.name" @close="swapping = null" @done="load" />
  </div>
</template>
