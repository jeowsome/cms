<script>
// Where to come back to after opening a song from this page.
let resume = null; // { month, year, date }
</script>

<script setup>
/** Leader workspace: a month of Sunday services — slots, auto-fill, songs, publish, attendance. */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { useSessionStore } from "@/stores/session";
import { toast, toastError } from "@/composables/useMusicToasts";
import { MONTHS, shiftMonth, fmtDate, fmtTime, fmtPractice, monthShort, dayNum, timeAgo, todayISO } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import SlotStatus from "@/components/music/SlotStatus.vue";
import InfoTip from "@/components/music/InfoTip.vue";
import MusicSheet from "@/components/music/MusicSheet.vue";
import AssignSheet from "@/components/music/AssignSheet.vue";
import SundaySheet from "@/components/music/SundaySheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";
import TeamActivities from "@/components/music/TeamActivities.vue";

const API = "church_management.api.music_schedule.";
const session = useSessionStore();
const now = new Date();
const back = resume;
resume = null;
const month = ref(back?.month || MONTHS[now.getMonth()]);
const year = ref(back?.year || now.getFullYear());
const board = ref(null);
const loading = ref(true);
const busy = reactive({});
const assigning = ref(null);
const planning = ref(null);
const openPast = reactive({}); // past Sundays are folded until opened (to log attendance)

async function load(showSkeleton = false) {
  if (showSkeleton) loading.value = true;
  try {
    board.value = await call(API + "get_board", { month: month.value, year: year.value });
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(async () => {
  await load(true);
  if (back) {
    await nextTick();
    jumpTo(back.date, true);
  }
});

let timer = null;
useRealtime("music_team_event", () => {
  clearTimeout(timer);
  timer = setTimeout(() => load(), 500);
});

function go(delta) {
  const m = shiftMonth(month.value, year.value, delta);
  month.value = m.month;
  year.value = m.year;
  statusFilter.value = null;
  load(true);
}

const memberInfo = computed(() => Object.fromEntries((board.value?.members || []).map((m) => [m.name, m])));
const days = computed(() => {
  const out = [];
  for (const s of board.value?.services || []) {
    let d = out.find((x) => x.date === s.date);
    if (!d) out.push((d = { date: s.date, services: [], info: s }));
    d.services.push(s);
  }
  return out;
});

const totals = computed(() => {
  const t = { slots: 0, accepted: 0, assigned: 0, open: 0 };
  for (const s of board.value?.services || []) {
    if (s.is_past) continue;
    for (const x of s.slots) {
      if (!x.required && !x.member) continue;
      t.slots += 1;
      t[x.status] += 1;
    }
  }
  return t;
});
const filledPct = computed(() => (totals.value.slots ? Math.round((100 * (totals.value.accepted + totals.value.assigned)) / totals.value.slots) : 0));

// Tap a count to see only those slots. Like the counts, it covers upcoming Sundays.
const STATUS_FILTERS = [
  { id: "accepted", label: "accepted", cls: "bg-emerald-50 text-emerald-800 ring-emerald-200", on: "bg-emerald-700 text-white ring-emerald-700" },
  { id: "assigned", label: "waiting", cls: "bg-amber-50 text-amber-800 ring-amber-200", on: "bg-amber-700 text-white ring-amber-700" },
  { id: "open", label: "open", cls: "bg-rose-50 text-rose-700 ring-rose-200", on: "bg-rose-700 text-white ring-rose-700" },
];
const statusFilter = ref(null);
const activeFilter = computed(() => STATUS_FILTERS.find((f) => f.id === statusFilter.value));
const isCounted = (svc, x) => !svc.is_past && (x.required || x.member);
function slotsOf(svc) {
  return statusFilter.value ? svc.slots.filter((x) => isCounted(svc, x) && x.status === statusFilter.value) : svc.slots;
}
const shownDays = computed(() => (statusFilter.value ? days.value.filter((d) => d.services.some((s) => slotsOf(s).length)) : days.value));
const isGap = (svc, x) => !x.member && !x.guest && !svc.led_by;
const openCount = (day) => day.services.reduce((n, s) => n + s.slots.filter((x) => isCounted(s, x) && x.status === "open").length, 0);

// Jump chips: scroll to a Sunday, and mark the one in view.
const activeDay = ref(null);
const dayId = (iso) => `sunday-${iso}`;
function jumpTo(iso, instant = false) {
  const calm = instant || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const area = document.getElementById("main-scroll-area");
  const el = document.getElementById(dayId(iso));
  if (!area || !el) return;
  // Stop below the part of the header that stays pinned (its `top` is negative).
  const head = area.querySelector("header");
  const pinned = head ? head.offsetHeight + (parseFloat(getComputedStyle(head).top) || 0) : 0;
  const top = area.scrollTop + el.getBoundingClientRect().top - area.getBoundingClientRect().top - pinned - 12;
  area.scrollTo({ top, behavior: calm ? "auto" : "smooth" });
}
// A picked song opens in practice mode, at its place in that Sunday's set.
const songsOf = (svc) => svc.setlist?.items || [];
const songLink = (svc, i) => ({ path: `/music/setlist/${encodeURIComponent(svc.setlist.name)}`, query: { i } });
const rememberPlace = (day) => { resume = { month: month.value, year: year.value, date: day.date }; };
let spy = null;
const inView = new Set();
watch(shownDays, async (list) => {
  await nextTick();
  spy?.disconnect();
  inView.clear();
  spy = new IntersectionObserver((entries) => {
    for (const e of entries) e.isIntersecting ? inView.add(e.target.id) : inView.delete(e.target.id);
    activeDay.value = shownDays.value.find((d) => inView.has(dayId(d.date)))?.date || activeDay.value;
  }, { root: document.getElementById("main-scroll-area"), rootMargin: "-120px 0px -55% 0px" });
  for (const d of list) {
    const el = document.getElementById(dayId(d.date));
    if (el) spy.observe(el);
  }
}, { flush: "post" });
onBeforeUnmount(() => spy?.disconnect());

const restCount = computed(() => (board.value?.members || []).filter((m) => m.needs_rest).length);
const status = computed(() => board.value?.schedule?.status || "Not started");

function onLeave(member, date) {
  return (memberInfo.value[member]?.unavailable || []).find((u) => u.from_date <= date && date <= u.to_date);
}

// Who leads a Sunday: the music team or a department, for that Sunday only.
const leadSheet = ref(null); // { date, name }
async function saveLead(department) {
  busy.lead = true;
  try {
    const r = await call(API + "set_led_by", { sunday_date: leadSheet.value.date, department });
    toast({ title: r.led_by ? `Led by ${r.led_by}` : "Led by the music team", body: fmtDate(leadSheet.value.date) });
    leadSheet.value = null;
    await load();
  } catch (e) {
    toastError(e);
  } finally {
    busy.lead = false;
  }
}

async function autoFill(svc) {
  const key = svc ? svc.key : "month";
  busy[key] = true;
  try {
    const r = await call(API + "auto_assign", {
      month: month.value, year: year.value,
      sunday_date: svc?.date || "", service_time: svc?.service || "",
    });
    toast(r.filled
      ? { title: `Filled ${r.filled} slot${r.filled > 1 ? "s" : ""}`, body: status.value === "Published" ? "The new people got a notification." : "Members are notified when you publish." }
      : { title: "Nothing to fill", body: "Every required slot already has someone, or nobody free fits.", tone: "info" });
    await load();
  } catch (e) {
    toastError(e);
  } finally {
    busy[key] = false;
  }
}

async function publish() {
  busy.publish = true;
  try {
    const args = { month: month.value, year: year.value };
    let r = await call(API + "publish_month", args);
    if (r.open_duties?.length) {
      if (!confirm(`Still nobody on:\n\n${r.open_duties.join("\n")}\n\nPublish anyway?`)) return;
      r = await call(API + "publish_month", { ...args, allow_open: 1 });
    }
    toast({ title: `${month.value} published`, body: `${r.notified} member${r.notified === 1 ? "" : "s"} notified.` });
    await load();
  } catch (e) {
    toastError(e);
  } finally {
    busy.publish = false;
  }
}

async function unpublish() {
  if (!confirm(`Move ${month.value} ${year.value} back to draft? Publish again when it's ready.`)) return;
  busy.publish = true;
  try {
    await call(API + "unpublish_month", { month: month.value, year: year.value });
    toast({ title: "Back to draft", tone: "info" });
    await load();
  } catch (e) {
    toastError(e);
  } finally {
    busy.publish = false;
  }
}

async function logAttendance(svc, slot, outcome) {
  const key = svc.key + slot.role + slot.slot_no;
  busy[key] = true;
  try {
    if (slot.attendance === outcome) {
      await call(API + "clear_attendance", { member: slot.member, sunday_date: svc.date, service_time: svc.service });
      slot.attendance = null;
    } else {
      await call(API + "log_attendance", { member: slot.member, sunday_date: svc.date, service_time: svc.service, outcome, music_role: slot.role });
      slot.attendance = outcome;
    }
  } catch (e) {
    toastError(e);
  } finally {
    busy[key] = false;
  }
}

function openAssign(svc, slot) {
  if (!session.isLeader || svc.is_past) return;
  assigning.value = { date: svc.date, service: svc.service, time: svc.time, role: slot.role, slot_no: slot.slot_no, label: slot.label, member: slot.member, guest: slot.guest, led_by: svc.led_by };
}

const ATTEND = [
  { id: "present", label: "On time", on: "bg-emerald-600 text-white", off: "text-emerald-700 hover:bg-emerald-50" },
  { id: "late", label: "Late", on: "bg-amber-500 text-white", off: "text-amber-700 hover:bg-amber-50" },
  { id: "no_show", label: "Missed", on: "bg-rose-600 text-white", off: "text-rose-700 hover:bg-rose-50" },
];

const isToday = (iso) => iso === todayISO();

function attendanceSummary(day) {
  let filled = 0, logged = 0, missed = 0;
  for (const s of day.services) for (const x of s.slots) {
    if (!x.member) continue;
    filled += 1;
    if (x.attendance) logged += 1;
    if (x.attendance === "no_show" || x.attendance === "neglected") missed += 1;
  }
  if (!filled) return "Nobody was scheduled";
  return `${logged}/${filled} attendance logged${missed ? ` · ${missed} missed` : ""}`;
}
</script>

<template>
  <div class="min-h-full bg-[#f5f2ed]">
    <MusicHeader title="Lineups" :subtitle="`${month} ${year} · Sunday morning & evening worship`">
      <div class="flex items-center rounded-xl bg-stone-100 p-1">
        <button class="flex h-8 w-8 items-center justify-center rounded-lg text-stone-600 hover:bg-white" aria-label="Previous month" @click="go(-1)">‹</button>
        <span class="min-w-[7.5rem] px-2 text-center text-sm font-bold text-stone-900">{{ month }} {{ year }}</span>
        <button class="flex h-8 w-8 items-center justify-center rounded-lg text-stone-600 hover:bg-white" aria-label="Next month" @click="go(1)">›</button>
      </div>
      <template v-if="!loading && days.length > 1" #strip>
        <div class="flex items-center gap-1.5 overflow-x-auto px-4 py-1.5 scrollbar-hide md:px-6" role="group" aria-label="Jump to a Sunday">
          <button
            v-if="activeFilter"
            class="inline-flex min-h-[36px] shrink-0 items-center gap-1.5 rounded-full px-3 text-xs font-bold ring-1"
            :class="activeFilter.on"
            aria-label="Show every slot again"
            @click="statusFilter = null"
          >Only {{ activeFilter.label }} <span aria-hidden="true">✕</span></button>
          <button
            v-for="d in shownDays" :key="d.date"
            class="inline-flex min-h-[36px] shrink-0 items-center gap-1.5 rounded-full px-3 text-xs font-bold ring-1 transition"
            :class="activeDay === d.date ? 'bg-stone-900 text-white ring-stone-900' : 'bg-white text-stone-700 ring-stone-200 hover:ring-stone-300'"
            :aria-current="activeDay === d.date ? 'true' : undefined"
            @click="jumpTo(d.date)"
          >
            {{ fmtDate(d.date, { month: "short", day: "numeric" }) }}
            <span
              v-if="openCount(d)"
              class="inline-flex min-w-[18px] items-center justify-center rounded-full px-1 text-[10px] leading-[18px]"
              :class="activeDay === d.date ? 'bg-white/20' : 'bg-rose-100 text-rose-800'"
              :title="`${openCount(d)} open`"
            >{{ openCount(d) }}<span class="sr-only"> open</span></span>
          </button>
        </div>
      </template>
    </MusicHeader>

    <div v-if="loading" class="mx-auto max-w-6xl space-y-4 p-4 md:p-6">
      <Skeleton class="h-28 rounded-3xl" />
      <Skeleton v-for="i in 3" :key="i" class="h-80 rounded-3xl" />
    </div>

    <div v-else-if="board" class="mx-auto max-w-6xl space-y-5 p-4 md:p-6">
      <!-- Why this person sees the page: only leaders do -->
      <p class="flex items-start gap-2.5 rounded-2xl bg-rose-50 px-4 py-3 text-sm leading-snug text-rose-900 ring-1 ring-rose-200">
        <svg class="mt-px h-4 w-4 shrink-0 text-rose-700" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9L12 2.5z" /></svg>
        <span>
          <b class="font-bold">You're seeing this page because you're {{ session.isAdmin ? "an administrator" : "assigned as a Music Team Leader" }}.</b>
          Changes you make here affect the whole team's lineups.
        </span>
      </p>

      <!-- Month summary + actions -->
      <section class="rounded-3xl bg-white p-4 shadow-sm ring-1 ring-stone-200/80 md:p-5">
        <div class="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div class="flex flex-wrap items-start gap-x-6 gap-y-3">
            <div>
              <p class="text-xs font-semibold text-stone-500">Status</p>
              <p class="mt-0.5 inline-flex items-center gap-2 font-display text-lg font-bold" :class="status === 'Published' ? 'text-emerald-700' : 'text-stone-900'">
                <span class="h-2 w-2 rounded-full" :class="status === 'Published' ? 'bg-emerald-500' : 'bg-amber-500'" />{{ status === "Published" ? "Published" : "Draft" }}
              </p>
            </div>
            <div>
              <p class="text-xs font-semibold text-stone-500">Filled</p>
              <p class="mt-0.5 font-display text-lg font-bold text-stone-900">{{ totals.accepted + totals.assigned }}<span class="text-stone-500">/{{ totals.slots }}</span></p>
              <div class="mt-1 h-1.5 w-24 overflow-hidden rounded-full bg-stone-100"><div class="h-full rounded-full bg-emerald-500" :style="{ width: filledPct + '%' }" /></div>
            </div>
            <div class="flex items-center gap-1.5 self-center text-xs font-semibold">
              <button
                v-for="f in STATUS_FILTERS" :key="f.id"
                class="min-h-[36px] rounded-full px-3 ring-1 transition md:min-h-[30px]"
                :class="statusFilter === f.id ? f.on : totals[f.id] ? f.cls + ' hover:brightness-95' : 'bg-stone-50 text-stone-500 ring-stone-200'"
                :disabled="!totals[f.id] && statusFilter !== f.id"
                :aria-pressed="statusFilter === f.id"
                :title="statusFilter === f.id ? 'Show every slot again' : `Show only ${f.label} slots`"
                @click="statusFilter = statusFilter === f.id ? null : f.id"
              >{{ totals[f.id] }} {{ f.label }}</button>
            </div>
            <div v-if="restCount" class="flex items-center self-center gap-1.5 text-xs font-semibold text-amber-800">
              <span class="h-2 w-2 animate-pulse rounded-full bg-amber-500" />{{ restCount }} need rest
              <InfoTip title="Needs rest">
                <p>Flagged after {{ board.settings.max_consecutive_before_rest }} services in a row, or 5 of the last 6. Auto-fill picks rested members first.</p>
              </InfoTip>
            </div>
          </div>
          <div class="flex shrink-0 flex-wrap gap-2">
            <button
              v-if="session.isLeader"
              class="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50 disabled:opacity-50"
              :disabled="busy.month"
              title="Fill every empty required slot with the best available member"
              @click="autoFill(null)"
            >
              <span v-if="busy.month" class="h-4 w-4 animate-spin rounded-full border-2 border-stone-200 border-t-stone-700" />
              <svg v-else class="h-4 w-4 text-violet-600" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904 9 18.75l-.813-2.846a4.5 4.5 0 0 0-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 0 0 3.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 0 0 3.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 0 0-3.09 3.09Z" /></svg>
              Auto-fill month
            </button>
            <template v-if="session.isLeader">
              <button
                v-if="status !== 'Published'"
                class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
                :disabled="busy.publish"
                @click="publish"
              >
                <span v-if="busy.publish" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
                Publish & notify
              </button>
              <button v-else class="rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50 disabled:opacity-50" :disabled="busy.publish" @click="unpublish">Back to draft</button>
            </template>
          </div>
        </div>
      </section>

      <TeamActivities />

      <!-- Open declines -->
      <section v-if="board.open_declines.length" class="rounded-3xl bg-amber-50 p-4 ring-1 ring-amber-200 md:p-5">
        <p class="flex items-center gap-2 text-sm font-bold text-amber-900">
          <span class="h-2 w-2 animate-pulse rounded-full bg-amber-500" />
          {{ board.open_declines.length }} declined slot{{ board.open_declines.length > 1 ? "s" : "" }} still need someone
        </p>
        <ul class="mt-3 space-y-2">
          <li v-for="d in board.open_declines" :key="d.name" class="flex flex-col gap-2 rounded-2xl bg-white p-3 ring-1 ring-amber-100 sm:flex-row sm:items-center">
            <MusicAvatar :id="d.member" :name="d.member_name" :src="d.image || ''" :size="32" />
            <p class="min-w-0 flex-1 text-sm text-stone-700">
              <b>{{ d.member_name }}</b> can't play <b>{{ d.music_role }}</b> · {{ fmtDate(d.sunday_date) }} {{ d.service_time }}
              <span class="text-stone-500">· {{ timeAgo(d.declined_at) }}</span>
              <span v-if="d.reason" class="block truncate text-xs text-stone-500">“{{ d.reason }}”</span>
            </p>
            <button
              class="rounded-xl bg-amber-600 px-3.5 py-2 text-sm font-bold text-white hover:bg-amber-700"
              @click="assigning = { date: d.sunday_date, service: d.service_time, time: board.settings.service_times[d.service_time], role: d.music_role, member: null }"
            >Find someone</button>
          </li>
        </ul>
      </section>

      <!-- Sundays -->
      <section v-if="statusFilter && !shownDays.length" class="rounded-3xl bg-white p-8 text-center text-sm text-stone-500 ring-1 ring-stone-200/80">
        No {{ activeFilter.label }} slots left. <button class="font-semibold text-rose-700 hover:underline" @click="statusFilter = null">Show every slot</button>
      </section>
      <section v-for="day in shownDays" :id="dayId(day.date)" :key="day.date" class="overflow-hidden rounded-3xl bg-white shadow-sm ring-1 ring-stone-200/80" :class="day.info.is_past ? 'opacity-90' : ''">
        <div class="flex flex-col gap-3 p-4 md:flex-row md:items-center md:p-5" :class="!day.info.is_past || openPast[day.date] ? 'border-b border-stone-100' : ''">
          <div class="flex items-center gap-3">
            <div class="flex h-14 w-14 shrink-0 flex-col items-center justify-center rounded-2xl" :class="isToday(day.date) ? 'bg-rose-700 text-white' : 'bg-rose-50 text-rose-800'">
              <span class="text-[10px] font-bold tracking-[0.14em] opacity-80">{{ monthShort(day.date) }}</span>
              <span class="font-display text-2xl font-extrabold leading-none">{{ dayNum(day.date) }}</span>
            </div>
            <div class="min-w-0">
              <p class="font-display text-base font-bold text-stone-900">
                {{ fmtDate(day.date, { weekday: "long", month: "long", day: "numeric" }) }}
                <span v-if="day.info.is_past" class="ml-1 rounded-full bg-stone-100 px-2 py-0.5 align-middle text-[10px] font-bold uppercase text-stone-500">Done</span>
              </p>
              <p v-if="day.info.is_past" class="text-[13px] text-stone-500">
                {{ attendanceSummary(day) }}
              </p>
              <p v-if="!day.info.is_past" class="truncate text-[13px] text-stone-500">
                {{ [day.info.theme, day.info.sermon_title].filter(Boolean).join(" · ") || "No theme yet" }}
              </p>
              <p v-if="day.info.led_by" class="mt-1 inline-flex rounded-full bg-sky-50 px-2.5 py-0.5 text-xs font-bold text-sky-800 ring-1 ring-inset ring-sky-200">Led by {{ day.info.led_by }}</p>
            </div>
          </div>
          <button
            v-if="!day.info.is_past && session.isLeader && day.info.led_by !== undefined"
            class="min-h-[36px] self-start rounded-xl bg-white px-3 text-xs font-bold text-stone-700 ring-1 ring-stone-200 hover:bg-stone-50 md:ml-auto md:self-center"
            :aria-label="`Change who leads ${fmtDate(day.date)}`"
            @click="leadSheet = { date: day.date, name: day.info.led_by }"
          >Who leads?</button>
          <button
            v-if="day.info.is_past"
            class="rounded-xl bg-stone-100 px-3.5 py-2 text-xs font-bold text-stone-700 hover:bg-stone-200 md:ml-auto"
            :aria-expanded="!!openPast[day.date]"
            @click="openPast[day.date] = !openPast[day.date]"
          >{{ openPast[day.date] ? "Hide" : session.isLeader ? "Log attendance" : "Show lineup" }}</button>
        </div>

        <div v-if="!day.info.is_past || openPast[day.date]" class="grid divide-y divide-stone-100 lg:grid-cols-2 lg:divide-x lg:divide-y-0">
          <div v-for="svc in day.services" :key="svc.key" class="min-w-0 px-4 py-3 md:px-5 md:py-4">
            <div class="mb-1.5 flex min-h-[32px] items-center justify-between">
              <p class="flex items-baseline gap-2">
                <span class="font-display text-base font-bold text-stone-900">{{ fmtTime(svc.time) }}</span>
                <span class="text-[11px] font-bold uppercase tracking-[0.14em]" :class="svc.service === 'Morning' ? 'text-rose-700' : 'text-stone-600'">{{ svc.service }}</span>
              </p>
              <button
                v-if="session.isLeader && !svc.is_past && svc.slots.some((x) => x.required && !x.member)"
                class="inline-flex items-center gap-1.5 rounded-xl bg-white px-3 py-1.5 text-xs font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50 disabled:opacity-50"
                :disabled="busy[svc.key]"
                @click="autoFill(svc)"
              >
                <span v-if="busy[svc.key]" class="h-3.5 w-3.5 animate-spin rounded-full border-2 border-stone-200 border-t-stone-700" />
                Auto-fill
              </button>
            </div>

            <!-- This service's own practice and songs -->
            <div v-if="!svc.is_past" class="mb-2.5 rounded-2xl bg-stone-50 p-3 ring-1 ring-stone-100">
              <div class="flex items-center justify-between gap-2">
                <p class="min-w-0 text-[13px] text-stone-600">
                  <template v-if="svc.practice_datetime">Practice {{ fmtPractice(svc.practice_datetime) }}<template v-if="svc.practice_location"> · {{ svc.practice_location }}</template></template>
                  <template v-else>No practice set</template>
                </p>
                <button
                  v-if="session.isLeader"
                  class="min-h-[36px] shrink-0 rounded-xl bg-white px-3 text-xs font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50 md:min-h-[30px]"
                  :aria-label="`${songsOf(svc).length ? 'Edit songs and practice' : 'Plan songs'}: ${svc.service}`"
                  @click="planning = { date: day.date, tab: 'songs', service: svc.service }"
                >{{ songsOf(svc).length ? "Edit songs & practice" : "Plan songs" }}</button>
              </div>
              <div class="mt-2 flex flex-wrap gap-1">
                <RouterLink
                  v-for="(it, i) in songsOf(svc)" :key="it.song + i"
                  :to="songLink(svc, i)"
                  class="inline-flex min-h-[36px] max-w-full items-center gap-1.5 rounded-full bg-white px-3 text-xs text-stone-700 ring-1 ring-stone-200 transition hover:text-rose-800 hover:ring-rose-300 md:min-h-[30px]"
                  :title="`Open ${it.title}`"
                  @click="rememberPlace(day)"
                ><span class="truncate">{{ it.title }}</span><b class="font-mono text-rose-800">{{ it.song_key || it.original_key }}</b></RouterLink>
                <span v-if="!songsOf(svc).length" class="text-xs text-stone-500">No songs yet</span>
              </div>
            </div>

            <p v-if="statusFilter && !slotsOf(svc).length" class="py-2 text-[13px] text-stone-500">No {{ activeFilter.label }} slots</p>
            <ul class="-mx-2 divide-y divide-stone-100">
              <li v-for="sl in slotsOf(svc)" :key="sl.role + sl.slot_no">
                <div
                  class="flex min-h-[48px] items-center gap-2.5 px-2 py-1 outline-none transition-colors focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-stone-400 md:min-h-[44px]"
                  :class="[
                    isGap(svc, sl) || onLeave(sl.member, svc.date) ? 'bg-rose-50/70' : '',
                    !svc.is_past && session.isLeader ? (isGap(svc, sl) || onLeave(sl.member, svc.date) ? 'cursor-pointer hover:bg-rose-100/70' : 'cursor-pointer hover:bg-stone-50') : '',
                  ]"
                  :role="!svc.is_past && session.isLeader ? 'button' : undefined"
                  :tabindex="!svc.is_past && session.isLeader ? 0 : undefined"
                  @click="openAssign(svc, sl)"
                  @keydown.enter="openAssign(svc, sl)"
                >
                  <MusicAvatar v-if="sl.member" :id="sl.member" :name="sl.member_name" :src="sl.image || ''" :size="28" />
                  <MusicAvatar v-else-if="sl.guest" :id="sl.guest" :name="sl.guest" :size="28" />
                  <span v-else class="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 border-dashed text-sm leading-none" :class="svc.led_by ? 'border-stone-300 text-stone-400' : 'border-rose-300 text-rose-500'" aria-hidden="true">+</span>
                  <span class="min-w-0 flex-1 xl:flex xl:items-center xl:gap-2">
                    <span class="block xl:truncate text-[11px] font-bold uppercase leading-[14px] tracking-wide text-stone-500 xl:w-32 xl:shrink-0" :title="sl.label">{{ sl.label }}</span>
                    <span class="block min-w-0 xl:flex-1">
                      <template v-if="sl.member">
                        <span class="flex items-center gap-1.5">
                          <span class="truncate text-sm font-semibold leading-5 text-stone-900">{{ sl.member_name }}</span>
                          <span v-if="memberInfo[sl.member]?.needs_rest && !svc.is_past" class="h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" title="Needs rest" />
                        </span>
                        <span v-if="onLeave(sl.member, svc.date)" class="block text-xs font-semibold text-rose-700">Marked away — reassign</span>
                        <span v-else-if="sl.auto_filled_from_name" class="block truncate text-xs text-violet-700">Filling in for {{ sl.auto_filled_from_name }}</span>
                      </template>
                      <span v-else-if="sl.guest" class="block truncate text-sm font-semibold leading-5 text-stone-900">{{ sl.guest }}</span>
                      <span v-else-if="svc.led_by" class="block truncate text-sm leading-5 text-stone-500">{{ svc.led_by }}</span>
                      <span v-else class="block truncate text-sm font-semibold leading-5 text-rose-700">{{ sl.decline ? `Open — ${sl.decline.member_name} declined` : "Open" }}</span>
                    </span>
                  </span>
                  <template v-if="sl.member">
                    <template v-if="svc.is_past && session.isLeader">
                      <span class="flex shrink-0 gap-0.5 rounded-xl bg-white p-0.5 ring-1 ring-stone-200" @click.stop>
                        <button
                          v-for="a in ATTEND" :key="a.id"
                          class="rounded-lg px-2 py-1 text-[11px] font-bold transition disabled:opacity-50"
                          :class="sl.attendance === a.id ? a.on : a.off"
                          :disabled="busy[svc.key + sl.role + sl.slot_no]"
                          :aria-pressed="sl.attendance === a.id"
                          @click="logAttendance(svc, sl, a.id)"
                        >{{ a.label }}</button>
                      </span>
                    </template>
                    <SlotStatus v-else :status="sl.status" size="xs" />
                  </template>
                  <span v-else-if="!svc.is_past && session.isLeader" class="shrink-0 text-xs font-bold" :class="svc.led_by ? 'text-stone-500' : 'text-rose-700'">{{ sl.guest ? "Change" : svc.led_by ? "Add name" : "Assign" }}</span>
                </div>
              </li>
            </ul>
          </div>
        </div>
      </section>
    </div>

    <MusicSheet v-if="leadSheet" eyebrow="Who leads?" size="sm" :title="fmtDate(leadSheet.date)" subtitle="Only for this Sunday. The monthly rule is on the Rotation page." @close="leadSheet = null">
      <label class="block">
        <span class="mb-1 block text-xs font-semibold text-stone-600">Department</span>
        <input v-model="leadSheet.name" class="cm-field" maxlength="60" placeholder="e.g. Men's Department" />
      </label>
      <p class="mt-2 text-[13px] text-stone-500">Auto-assign and volunteering skip a department's Sunday. People already on it stay.</p>
      <template #footer>
        <button class="mr-auto min-h-[44px] rounded-xl px-3 text-sm font-semibold text-stone-600 hover:bg-stone-100" :disabled="busy.lead" @click="saveLead('Music Team')">Music team leads</button>
        <button class="min-h-[44px] rounded-xl bg-rose-700 px-5 text-sm font-bold text-white hover:bg-rose-800 disabled:opacity-50" :disabled="busy.lead || !leadSheet.name?.trim()" @click="saveLead(leadSheet.name)">Save</button>
      </template>
    </MusicSheet>
    <AssignSheet v-if="assigning" :item="assigning" @close="assigning = null" @done="load()" />
    <SundaySheet v-if="planning" :date="planning.date" :tab="planning.tab" :service="planning.service" @close="planning = null; load()" />
  </div>
</template>
