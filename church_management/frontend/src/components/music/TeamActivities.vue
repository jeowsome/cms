<script setup>
/**
 * Reminder of the music team's own dates on the church calendar (fellowships,
 * retreat, parties), nearest first, where each member says whether they're
 * going. They are planned in the GPOA, so nothing is typed twice. Shows nothing
 * when there are none.
 */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { toastError } from "@/composables/useMusicToasts";
import { daysUntil, dayNum, fmtDate, fmtTime, monthShort, relDays } from "@/utils/musicFormat";
import TentativeTag from "@/components/TentativeTag.vue";

const API = "church_management.api.music_lineups.";
const SHOWN = 2;
const emit = defineEmits(["loaded"]);
const items = ref([]);
const all = ref(false);
const busy = ref("");
const open = ref(""); // the activity whose names are shown
async function load() {
  try {
    items.value = (await call(API + "get_activities")) || [];
    emit("loaded", items.value);
  } catch {
    // the page works without it
  }
}
onMounted(load);
let timer = null;
useRealtime("music_team_event", (m) => {
  if (m?.action !== "activity_reply") return;
  clearTimeout(timer);
  timer = setTimeout(load, 400);
});

const REPLIES = [
  { id: "Going", on: "bg-[#0E9F6E] text-white ring-[#0E9F6E]" },
  { id: "Not going", on: "bg-stone-800 text-white ring-stone-800" },
];
// Tapping the chosen answer again takes it back.
async function answer(a, reply) {
  busy.value = a.name;
  try {
    await call(API + "reply_activity", { activity: a.name, reply: a.my_reply === reply ? "" : reply });
    await load();
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = "";
  }
}
function summary(a) {
  const out = [`${a.going.length} going`];
  if (a.not_going_count) out.push(`${a.not_going_count} not going`);
  if (a.no_answer?.length) out.push(`${a.no_answer.length} no answer`);
  return out.join(" · ");
}
const groups = (a) => [
  { label: "Going", names: a.going },
  { label: "Not going", names: a.not_going || [] },
  { label: "No answer yet", names: a.no_answer || [] },
].filter((g) => g.names.length);
const shown = computed(() => (all.value ? items.value : items.value.slice(0, SHOWN)));
const soon = (a) => daysUntil(a.start_date) <= 7;
function when(a) {
  const day = { weekday: "short", month: "short", day: "numeric" };
  const dates = a.end_date !== a.start_date ? `${fmtDate(a.start_date, day)} to ${fmtDate(a.end_date, day)}` : fmtDate(a.start_date, day);
  const time = a.start_time ? fmtTime(a.start_time) : a.all_day ? "All day" : "Time to be announced";
  return [dates, time, a.place].filter(Boolean).join(" · ");
}
const rel = (a) => (daysUntil(a.start_date) < 0 ? "Happening now" : relDays(a.start_date));
</script>

<template>
  <section v-if="items.length" class="rounded-3xl border border-[#E7E2D8] bg-white p-4" aria-label="Music team activities">
    <div class="mb-2 flex items-center justify-between gap-2">
      <h2 class="text-[11px] font-bold uppercase tracking-[0.14em] text-stone-500">Team activities</h2>
      <RouterLink to="/calendar" class="text-xs font-semibold text-stone-500 hover:text-[#A91038]">Church calendar →</RouterLink>
    </div>
    <ul class="space-y-1.5">
      <li
        v-for="a in shown" :key="a.name"
        class="rounded-2xl p-2 ring-1"
        :class="soon(a) ? 'bg-amber-50 ring-amber-200' : 'bg-stone-50/70 ring-stone-100'"
      >
        <div class="flex items-center gap-3">
        <span class="flex w-11 shrink-0 flex-col items-center rounded-xl bg-white py-1.5 text-stone-800 ring-1 ring-stone-200">
          <span class="text-[9px] font-bold tracking-wider text-stone-500">{{ monthShort(a.start_date) }}</span>
          <span class="font-display text-lg font-extrabold leading-none">{{ dayNum(a.start_date) }}</span>
        </span>
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-semibold leading-snug text-stone-900">{{ a.title }} <TentativeTag :activity="a" /></span>
          <span class="block text-[13px] leading-snug text-stone-600">{{ when(a) }}</span>
          <span v-if="a.notes" class="block text-[13px] leading-snug text-stone-500">{{ a.notes }}</span>
        </span>
        <span class="shrink-0 text-xs font-bold" :class="soon(a) ? 'text-amber-800' : 'text-stone-500'">{{ rel(a) }}</span>
        </div>
        <p v-if="a.moved" class="mt-2 px-1 text-[13px] font-semibold text-amber-800">The date changed since you answered. Are you still going?</p>
        <div class="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <div v-if="a.can_reply" class="flex gap-1.5" role="group" :aria-label="`Are you going to ${a.title}, ${fmtDate(a.start_date)}?`">
            <button
              v-for="r in REPLIES" :key="r.id"
              class="min-h-[40px] rounded-full px-4 text-sm font-semibold ring-1 transition disabled:opacity-60"
              :class="a.my_reply === r.id ? r.on : 'bg-white text-stone-700 ring-stone-300 hover:bg-stone-50'"
              :aria-pressed="a.my_reply === r.id"
              :disabled="busy === a.name"
              @click="answer(a, r.id)"
            >{{ a.my_reply === r.id ? "✓ " : "" }}{{ r.id }}</button>
          </div>
          <button
            v-if="groups(a).length"
            class="min-h-[40px] text-[13px] font-semibold text-stone-600 underline decoration-stone-300 underline-offset-2 hover:text-[#A91038]"
            :aria-expanded="open === a.name"
            @click="open = open === a.name ? '' : a.name"
          >{{ summary(a) }}</button>
          <span v-else class="text-[13px] text-stone-500">{{ summary(a) }}</span>
        </div>
        <dl v-if="open === a.name" class="mt-1 space-y-1.5 px-1 pb-1 text-[13px] leading-snug">
          <div v-for="g in groups(a)" :key="g.label">
            <dt class="font-semibold text-stone-800">{{ g.label }} ({{ g.names.length }})</dt>
            <dd class="text-stone-600">{{ g.names.join(", ") }}</dd>
          </div>
        </dl>
      </li>
    </ul>
    <button v-if="items.length > SHOWN" class="mt-2 min-h-[36px] text-sm font-semibold text-[#A91038] hover:underline" :aria-expanded="all" @click="all = !all">
      {{ all ? "Show fewer" : `Show all ${items.length}` }}
    </button>
  </section>
</template>
