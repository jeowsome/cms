<script setup>
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import AppButton from "@/components/AppButton.vue";
import DeptBadge from "@/components/DeptBadge.vue";
import PageHeader from "@/components/PageHeader.vue";
import { fmtDate } from "@/utils/calendar";

/**
 * The church calendar's audit log: who created, edited or deleted an
 * activity, when, and what changed. Changes one regular activity made to
 * many dates at once are shown as one entry that opens.
 * `?activity=CA-…` shows the history of one activity.
 */
const API = "church_management.api.calendar_log.";
const LIMIT = 500;
const route = useRoute();
const router = useRouter();

const blank = () => ({ from_date: "", to_date: "", user: "", action: "", department: "", year: "", text: "" });
const f = ref(blank());
const text = ref("");
const activity = computed(() => String(route.query.activity || ""));

const { data: options } = useQuery({ key: ["calendar-log-options"], query: () => call(API + "options") });
const { data, isPending, error } = useQuery({
  key: () => ["calendar-log", activity.value, JSON.stringify(f.value)],
  query: () => call(API + "search", { ...f.value, activity: activity.value, limit: LIMIT }),
});
const filtered = computed(() => Object.values(f.value).some(Boolean));
function clear() {
  f.value = blank();
  text.value = "";
}

/** Entries, with the ones made together by a regular activity as one group. */
const groups = computed(() => {
  const out = [];
  const byKey = {};
  for (const r of data.value?.rows || []) {
    const key = r.batch ? `${r.batch}:${r.action}` : r.name;
    if (!byKey[key]) out.push((byKey[key] = { key, first: r, rows: [] }));
    byKey[key].rows.push(r);
  }
  return out;
});
const open = ref(new Set());
function toggle(key) {
  const s = new Set(open.value);
  s.has(key) ? s.delete(key) : s.add(key);
  open.value = s;
}

const ACTION_CLASS = {
  Created: "bg-emerald-100 text-emerald-800",
  Edited: "bg-sky-100 text-sky-800",
  Deleted: "bg-red-100 text-red-700",
};
function fmtWhen(ts) {
  return new Date(ts.slice(0, 19).replace(" ", "T")).toLocaleString("en-PH", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
}
function dateOf(r) {
  return r.activity_date ? fmtDate(r.activity_date, { weekday: "short", month: "short", day: "numeric", year: "numeric" }) : `No date yet${r.year ? ` (${r.year})` : ""}`;
}
const selected = computed(() => (activity.value ? data.value?.rows?.[0] : null));
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <PageHeader title="Calendar change log" subtitle="Who added, edited or deleted church activities, when, and what changed. Entries can't be edited or deleted.">
      <template #actions><AppButton size="sm" variant="secondary" @click="router.push('/calendar')">Calendar</AppButton></template>
    </PageHeader>

    <div v-if="activity" class="mb-4 p-3 rounded-2xl bg-brand-50 text-sm text-brand-900 flex flex-wrap items-center justify-between gap-2">
      <span>History of <b>{{ selected?.title || activity }}</b></span>
      <router-link :to="{ name: 'CalendarLog' }" class="text-xs font-semibold underline">Show every activity</router-link>
    </div>

    <form v-else class="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-4 bg-white rounded-2xl border border-gray-200 p-4 items-end" @submit.prevent="f.text = text">
      <label class="block"><span class="text-xs font-semibold text-gray-600">From</span><input v-model="f.from_date" type="date" class="cm-field mt-1" /></label>
      <label class="block"><span class="text-xs font-semibold text-gray-600">To</span><input v-model="f.to_date" type="date" class="cm-field mt-1" /></label>
      <label class="block"><span class="text-xs font-semibold text-gray-600">Action</span>
        <select v-model="f.action" class="cm-field cm-select mt-1"><option value="">Any</option><option v-for="a in Object.keys(ACTION_CLASS)" :key="a">{{ a }}</option></select></label>
      <label class="block"><span class="text-xs font-semibold text-gray-600">Who</span>
        <select v-model="f.user" class="cm-field cm-select mt-1"><option value="">Anyone</option><option v-for="u in options?.users || []" :key="u.value" :value="u.value">{{ u.label }}</option></select></label>
      <label class="block"><span class="text-xs font-semibold text-gray-600">Department</span>
        <select v-model="f.department" class="cm-field cm-select mt-1"><option value="">All</option><option v-for="d in options?.departments || []" :key="d">{{ d }}</option></select></label>
      <label class="block"><span class="text-xs font-semibold text-gray-600">Calendar year</span>
        <select v-model="f.year" class="cm-field cm-select mt-1"><option value="">All</option><option v-for="y in options?.years || []" :key="y" :value="y">{{ y }}</option></select></label>
      <label class="block col-span-2"><span class="text-xs font-semibold text-gray-600">Search</span>
        <span class="flex gap-2 mt-1"><input v-model="text" type="search" class="cm-field" placeholder="Activity or changed value" @search="f.text = text" /><AppButton type="submit">Search</AppButton></span></label>
    </form>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>
    <div v-else-if="!groups.length" class="p-8 text-center bg-white rounded-2xl border border-gray-200 text-sm text-gray-500">
      {{ filtered ? "No changes match these filters." : "No changes recorded yet." }}
      <button v-if="filtered" type="button" class="font-semibold text-brand-700 underline" @click="clear">Clear filters</button>
    </div>
    <template v-else>
      <p class="px-1 mb-2 text-xs text-gray-500">
        {{ data.more ? `The latest ${data.rows.length} changes. Narrow the filters to see older ones.` : `${data.rows.length} ${data.rows.length === 1 ? "change" : "changes"}` }}
        <button v-if="filtered" type="button" class="ml-1 font-semibold text-brand-700 underline" @click="clear">Clear filters</button>
      </p>
      <ul class="bg-white rounded-2xl border border-gray-200 divide-y divide-gray-100">
        <li v-for="g in groups" :key="g.key" class="px-4 py-3 sm:flex sm:gap-4">
          <div class="sm:w-44 shrink-0 text-xs text-gray-500">
            <p class="tabular">{{ fmtWhen(g.first.timestamp) }}</p>
            <p class="font-semibold text-gray-800">{{ g.first.user_name }}</p>
          </div>
          <div class="min-w-0 flex-1 mt-1 sm:mt-0">
            <p class="text-sm text-gray-900">
              <span class="inline-block mr-1.5 px-1.5 rounded-md text-[11px] font-bold leading-5" :class="ACTION_CLASS[g.first.action]">{{ g.first.action }}</span>
              <DeptBadge :department="g.first.department" class="mr-1.5" />
              <span class="font-semibold">{{ g.first.title }}</span>
              <span class="text-gray-500"> · {{ g.rows.length > 1 ? `${g.rows.length} dates` : dateOf(g.first) }}</span>
              <span v-if="g.rows.length === 1 && !g.first.exists && g.first.action !== 'Deleted'" class="text-gray-400"> · since deleted</span>
            </p>
            <p v-if="g.first.source" class="text-xs text-gray-500 mt-0.5">{{ g.first.source }}</p>

            <template v-if="g.rows.length > 1">
              <button type="button" class="mt-1 text-xs font-semibold text-brand-700 hover:underline" :aria-expanded="open.has(g.key)" @click="toggle(g.key)">{{ open.has(g.key) ? "Hide the dates" : "Show the dates" }}</button>
              <ul v-if="open.has(g.key)" class="mt-1 space-y-1.5 text-xs text-gray-600">
                <li v-for="r in g.rows" :key="r.name">
                  <span class="font-semibold text-gray-800">{{ dateOf(r) }}</span>
                  <span v-if="r.action === 'Edited'"> · <template v-for="(c, i) in r.changes" :key="i">{{ i ? "; " : "" }}{{ c.label }}: {{ c.from || "blank" }} → {{ c.to || "blank" }}</template></span>
                </li>
              </ul>
            </template>

            <dl v-else-if="g.first.action === 'Edited'" class="mt-1.5 space-y-1 text-xs">
              <div v-for="(c, i) in g.first.changes" :key="i" class="sm:flex sm:gap-2">
                <dt class="sm:w-32 shrink-0 font-semibold text-gray-600">{{ c.label }}</dt>
                <dd class="min-w-0 whitespace-pre-line break-words"><span class="text-gray-500 line-through decoration-gray-300">{{ c.from || "blank" }}</span> <span class="text-gray-400" aria-label="changed to">→</span> <span class="text-gray-900">{{ c.to || "blank" }}</span></dd>
              </div>
            </dl>

            <template v-else-if="g.first.changes.length">
              <button type="button" class="mt-1 text-xs font-semibold text-brand-700 hover:underline" :aria-expanded="open.has(g.key)" @click="toggle(g.key)">{{ open.has(g.key) ? "Hide details" : "Show details" }}</button>
              <dl v-if="open.has(g.key)" class="mt-1.5 space-y-1 text-xs">
                <div v-for="(c, i) in g.first.changes" :key="i" class="sm:flex sm:gap-2">
                  <dt class="sm:w-32 shrink-0 font-semibold text-gray-600">{{ c.label }}</dt>
                  <dd class="min-w-0 whitespace-pre-line break-words text-gray-900">{{ c.to || c.from }}</dd>
                </div>
              </dl>
            </template>
          </div>
        </li>
      </ul>
    </template>
  </div>
</template>
