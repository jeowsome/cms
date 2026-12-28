<script setup>
/** Leader workspace: a month of Sunday services — slots, auto-fill, songs, publish, attendance. */
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { useSessionStore } from "@/stores/session";
import { toast, toastError } from "@/composables/useMusicToasts";
import { MONTHS, shiftMonth, fmtDate, fmtTime, fmtPractice, monthShort, dayNum, timeAgo, todayISO } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import SlotStatus from "@/components/music/SlotStatus.vue";
import InfoTip from "@/components/music/InfoTip.vue";
import AssignSheet from "@/components/music/AssignSheet.vue";
import SundaySheet from "@/components/music/SundaySheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const API = "church_management.api.music_schedule.";
const session = useSessionStore();
const now = new Date();
const month = ref(MONTHS[now.getMonth()]);
const year = ref(now.getFullYear());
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
onMounted(() => load(true));

let timer = null;
useRealtime("music_team_event", () => {
  clearTimeout(timer);
  timer = setTimeout(() => load(), 500);
});

function go(delta) {
  const m = shiftMonth(month.value, year.value, delta);
  month.value = m.month;
  year.value = m.year;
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
const restCount = computed(() => (board.value?.members || []).filter((m) => m.needs_rest).length);
const status = computed(() => board.value?.schedule?.status || "Not started");

function onLeave(member, date) {
  return (memberInfo.value[member]?.unavailable || []).find((u) => u.from_date <= date && date <= u.to_date);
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
    const r = await call(API + "publish_month", { month: month.value, year: year.value });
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
  assigning.value = { date: svc.date, service: svc.service, time: svc.time, role: slot.role, slot_no: slot.slot_no, label: slot.label, member: slot.member };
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
    </MusicHeader>

    <div v-if="loading" class="mx-auto max-w-6xl space-y-4 p-4 md:p-6">
      <Skeleton class="h-28 rounded-3xl" />
      <Skeleton v-for="i in 3" :key="i" class="h-80 rounded-3xl" />
    </div>

    <div v-else-if="board" class="mx-auto max-w-6xl space-y-5 p-4 md:p-6">
      <!-- Month summary + actions -->
      <section class="rounded-3xl bg-white p-4 shadow-sm ring-1 ring-stone-200/80 md:p-5">
        <div class="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div class="flex flex-wrap items-center gap-x-6 gap-y-3">
            <div>
              <p class="text-xs font-semibold text-stone-500">Status</p>
              <p class="mt-0.5 inline-flex items-center gap-2 font-display text-lg font-bold" :class="status === 'Published' ? 'text-emerald-700' : 'text-stone-900'">
                <span class="h-2 w-2 rounded-full" :class="status === 'Published' ? 'bg-emerald-500' : 'bg-amber-500'" />{{ status === "Published" ? "Published" : "Draft" }}
              </p>
            </div>
            <div>
              <p class="text-xs font-semibold text-stone-500">Filled</p>
              <p class="mt-0.5 font-display text-lg font-bold text-stone-900">{{ totals.accepted + totals.assigned }}<span class="text-stone-500">/{{ totals.slots }}</span></p>
            </div>
            <div class="flex items-center gap-1.5 text-xs font-semibold">
              <span class="rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-800 ring-1 ring-emerald-200">{{ totals.accepted }} accepted</span>
              <span class="rounded-full bg-amber-50 px-2.5 py-1 text-amber-800 ring-1 ring-amber-200">{{ totals.assigned }} waiting</span>
              <span class="rounded-full px-2.5 py-1 ring-1" :class="totals.open ? 'bg-rose-50 text-rose-700 ring-rose-200' : 'bg-stone-50 text-stone-500 ring-stone-200'">{{ totals.open }} open</span>
            </div>
            <div v-if="restCount" class="flex items-center gap-1.5 text-xs font-semibold text-amber-800">
              <span class="h-2 w-2 animate-pulse rounded-full bg-amber-500" />{{ restCount }} need rest
              <InfoTip title="Needs rest">
                <p>Flagged after {{ board.settings.max_consecutive_before_rest }} services in a row, or 5 of the last 6. Auto-fill picks rested members first.</p>
              </InfoTip>
            </div>
          </div>
          <div class="flex flex-wrap gap-2">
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

      <!-- Open declines -->
      <section v-if="board.open_declines.length" class="rounded-3xl bg-amber-50 p-4 ring-1 ring-amber-200 md:p-5">
        <p class="flex items-center gap-2 text-sm font-bold text-amber-900">
          <span class="h-2 w-2 animate-pulse rounded-full bg-amber-500" />
          {{ board.open_declines.length }} declined slot{{ board.open_declines.length > 1 ? "s" : "" }} still need someone
        </p>
        <ul class="mt-3 space-y-2">
          <li v-for="d in board.open_declines" :key="d.name" class="flex flex-col gap-2 rounded-2xl bg-white p-3 ring-1 ring-amber-100 sm:flex-row sm:items-center">
            <MusicAvatar :id="d.member" :name="d.member_name" :size="32" />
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
      <section v-for="day in days" :key="day.date" class="overflow-hidden rounded-3xl bg-white shadow-sm ring-1 ring-stone-200/80" :class="day.info.is_past ? 'opacity-90' : ''">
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
              <p v-if="day.info.practice_datetime && !day.info.is_past" class="text-[13px] text-stone-500">Practice {{ fmtPractice(day.info.practice_datetime) }}<template v-if="day.info.practice_location"> · {{ day.info.practice_location }}</template></p>
            </div>
          </div>
          <button
            v-if="day.info.is_past"
            class="rounded-xl bg-stone-100 px-3.5 py-2 text-xs font-bold text-stone-700 hover:bg-stone-200 md:ml-auto"
            :aria-expanded="!!openPast[day.date]"
            @click="openPast[day.date] = !openPast[day.date]"
          >{{ openPast[day.date] ? "Hide" : session.isLeader ? "Log attendance" : "Show lineup" }}</button>
          <div v-else class="flex flex-1 items-center gap-2 md:justify-end">
            <div class="flex min-w-0 flex-1 flex-wrap gap-1 md:justify-end">
              <span
                v-for="(it, i) in (day.info.setlist?.items || []).slice(0, 5)" :key="it.song + i"
                class="inline-flex max-w-[11rem] items-center gap-1 truncate rounded-full bg-stone-50 px-2.5 py-1 text-xs text-stone-700 ring-1 ring-stone-200"
              ><span class="truncate">{{ it.title }}</span><b class="font-mono text-rose-800">{{ it.song_key || it.original_key }}</b></span>
              <span v-if="!(day.info.setlist?.items || []).length" class="text-xs text-stone-500">No songs yet</span>
            </div>
            <button
              v-if="session.isLeader"
              class="shrink-0 rounded-xl bg-white px-3.5 py-2 text-xs font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50"
              @click="planning = { date: day.date, tab: 'songs' }"
            >{{ (day.info.setlist?.items || []).length ? "Edit songs & practice" : "Plan songs" }}</button>
          </div>
        </div>

        <div v-if="!day.info.is_past || openPast[day.date]" class="grid divide-y divide-stone-100 md:grid-cols-2 md:divide-x md:divide-y-0">
          <div v-for="svc in day.services" :key="svc.key" class="p-4 md:p-5">
            <div class="mb-3 flex items-center justify-between">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-[0.14em]" :class="svc.service === 'Morning' ? 'text-rose-700' : 'text-stone-600'">{{ svc.service }}</p>
                <p class="font-display text-lg font-bold text-stone-900">{{ fmtTime(svc.time) }}</p>
              </div>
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

            <ul class="space-y-1.5">
              <li v-for="sl in svc.slots" :key="sl.role + sl.slot_no">
                <div
                  class="group flex items-center gap-3 rounded-2xl p-2 pr-3 transition"
                  :class="[
                    !sl.member ? 'border-2 border-dashed border-rose-200 bg-rose-50/30' : onLeave(sl.member, svc.date) ? 'bg-rose-50 ring-1 ring-rose-200' : 'bg-stone-50/80 ring-1 ring-stone-100',
                    !svc.is_past && session.isLeader ? 'cursor-pointer hover:bg-white hover:shadow-sm hover:ring-rose-200' : '',
                  ]"
                  :role="!svc.is_past && session.isLeader ? 'button' : undefined"
                  :tabindex="!svc.is_past && session.isLeader ? 0 : undefined"
                  @click="openAssign(svc, sl)"
                  @keydown.enter="openAssign(svc, sl)"
                >
                  <template v-if="sl.member">
                    <MusicAvatar :id="sl.member" :name="sl.member_name" :size="34" />
                    <span class="min-w-0 flex-1">
                      <span class="block text-[11px] font-bold uppercase tracking-wide text-stone-500">{{ sl.label }}</span>
                      <span class="flex items-center gap-1.5">
                        <span class="truncate text-sm font-semibold text-stone-900">{{ sl.member_name }}</span>
                        <span v-if="memberInfo[sl.member]?.needs_rest && !svc.is_past" class="h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" title="Needs rest" />
                      </span>
                      <span v-if="onLeave(sl.member, svc.date)" class="block text-xs font-semibold text-rose-700">Marked away — reassign</span>
                      <span v-else-if="sl.auto_filled_from_name" class="block truncate text-xs text-violet-700">Filling in for {{ sl.auto_filled_from_name }}</span>
                    </span>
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
                  <template v-else>
                    <span class="flex h-[34px] w-[34px] shrink-0 items-center justify-center rounded-full border-2 border-dashed border-rose-300 text-rose-400">+</span>
                    <span class="min-w-0 flex-1">
                      <span class="block text-[11px] font-bold uppercase tracking-wide text-stone-500">{{ sl.label }}</span>
                      <span class="block text-sm font-semibold text-rose-700">{{ sl.decline ? `Open — ${sl.decline.member_name} declined` : "Open" }}</span>
                    </span>
                    <span v-if="!svc.is_past && session.isLeader" class="text-xs font-bold text-rose-700">Assign</span>
                  </template>
                </div>
              </li>
            </ul>
          </div>
        </div>
      </section>
    </div>

    <AssignSheet v-if="assigning" :item="assigning" @close="assigning = null" @done="load()" />
    <SundaySheet v-if="planning" :date="planning.date" :tab="planning.tab" @close="planning = null; load()" />
  </div>
</template>
