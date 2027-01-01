<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import { useGpoaYear } from "@/composables/useGpoaYear";
import AppButton from "@/components/AppButton.vue";
import YearSwitcher from "@/components/YearSwitcher.vue";
import { deptColor, deptShort, fmtDate, peso } from "@/utils/calendar";

/** GPOA › Budget Report: how much each department's plan costs (regular
 * activities, planned one-time events and budget requests) and the total
 * cost of the planned events. */
const router = useRouter();
const { year, years } = useGpoaYear("/gpoa/report");
const { data, isPending, error } = useQuery({
  key: () => ["gpoa-budget-report", year.value],
  query: () => call("church_management.api.gpoa.get_budget_report", { year: year.value }),
});

const rows = computed(() => data.value?.rows || []);
const max = computed(() => Math.max(1, ...rows.value.map((r) => r.total)));
const open = ref(new Set());
function toggle(d) {
  const s = new Set(open.value);
  s.has(d) ? s.delete(d) : s.add(d);
  open.value = s;
}
const events = computed(() =>
  rows.value
    .flatMap((r) => r.event_rows.map((e) => ({ ...e, department: r.department })))
    .sort((a, b) => (a.start_date || "9999").localeCompare(b.start_date || "9999")) // no date yet: last
);
const unbudgeted = computed(() => events.value.filter((e) => !e.amount).length);

function share(v) {
  const t = data.value?.totals?.total || 0;
  return t ? `${Math.round((v / t) * 100)}%` : "—";
}

function exportCsv() {
  const q = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = [["Department", "Regular activities", "Planned events", "Budget requests", "Total"].map(q).join(",")];
  for (const r of rows.value) lines.push([r.department, r.regular, r.events, r.requests, r.total].map(q).join(","));
  const t = data.value.totals;
  lines.push(["Total", t.regular, t.events, t.requests, t.total].map(q).join(","));
  lines.push("");
  lines.push(["Date", "Department", "Planned event", "Status", "Cost"].map(q).join(","));
  for (const e of events.value) lines.push([e.start_date || "No date yet", e.department, e.title, e.status, e.amount].map(q).join(","));
  const blob = new Blob([lines.join("\n")], { type: "text/csv" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `GPOA ${year.value} budget by department.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-6xl mx-auto w-full">
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
      <div class="min-w-0">
        <h1 class="text-xl sm:text-2xl font-bold text-gray-900">Budget Report</h1>
        <p class="text-xs sm:text-sm text-gray-500 mt-0.5">GPOA {{ year }} · budget per department and the cost of the planned events</p>
      </div>
      <div class="flex items-center gap-2">
        <AppButton v-if="data?.exists" size="sm" variant="secondary" @click="exportCsv">Export CSV</AppButton>
        <YearSwitcher v-model="year" :years="years" />
      </div>
    </div>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>
    <div v-else-if="!data.exists" class="p-8 bg-white rounded-2xl border border-gray-200 text-center">
      <p class="text-gray-700 font-semibold">No GPOA for {{ year }} yet.</p>
      <AppButton class="mt-4" @click="router.push(`/gpoa/${year}`)">Open GPOA {{ year }}</AppButton>
    </div>

    <template v-else>
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
        <div class="bg-white rounded-2xl border border-gray-200 p-3">
          <p class="text-[11px] font-semibold text-gray-500">Total budget</p>
          <p class="text-lg font-bold tabular">{{ peso(data.totals.total) }}</p>
          <p class="text-[11px] text-gray-400">{{ rows.length }} departments</p>
        </div>
        <div class="bg-white rounded-2xl border border-gray-200 p-3">
          <p class="text-[11px] font-semibold text-gray-500">Regular activities</p>
          <p class="text-lg font-bold tabular">{{ peso(data.totals.regular) }}</p>
          <p class="text-[11px] text-gray-400">{{ data.counts.regular }} repeating activities</p>
        </div>
        <div class="bg-white rounded-2xl border border-brand-200 bg-brand-50/40 p-3">
          <p class="text-[11px] font-semibold text-gray-500">Planned events</p>
          <p class="text-lg font-bold tabular">{{ peso(data.totals.events) }}</p>
          <p class="text-[11px] text-gray-400">{{ data.counts.events }} events<template v-if="unbudgeted"> · {{ unbudgeted }} without a budget</template></p>
        </div>
        <div class="bg-white rounded-2xl border border-gray-200 p-3">
          <p class="text-[11px] font-semibold text-gray-500">Budget requests</p>
          <p class="text-lg font-bold tabular">{{ peso(data.totals.requests) }}</p>
          <p class="text-[11px] text-gray-400">{{ data.counts.requests }} requests, not declined or on hold</p>
        </div>
      </div>

      <!-- Per department -->
      <div class="bg-white rounded-2xl border border-gray-200 overflow-x-auto mb-6">
        <table class="min-w-full text-sm">
          <thead>
            <tr class="bg-gray-50 text-[11px] uppercase text-gray-500">
              <th class="text-left px-3 py-2">Department</th>
              <th class="text-right px-3 py-2">Regular</th>
              <th class="text-right px-3 py-2">Planned events</th>
              <th class="text-right px-3 py-2">Requests</th>
              <th class="text-right px-3 py-2">Total</th>
              <th class="px-3 py-2 w-40 hidden sm:table-cell">Share</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="r in rows" :key="r.department">
              <tr class="border-t border-gray-100 hover:bg-gray-50 cursor-pointer" :aria-expanded="open.has(r.department)" @click="toggle(r.department)">
                <td class="px-3 py-2 font-semibold whitespace-nowrap">
                  <span class="text-gray-400 text-xs mr-1">{{ open.has(r.department) ? "▾" : "▸" }}</span>
                  <span class="inline-block w-2 h-2 rounded-full mr-1.5" :class="deptColor(r.department).dot" />{{ r.department }}
                </td>
                <td class="px-3 py-2 text-right tabular">{{ r.regular ? peso(r.regular) : "—" }}</td>
                <td class="px-3 py-2 text-right tabular">{{ r.events ? peso(r.events) : "—" }}</td>
                <td class="px-3 py-2 text-right tabular">{{ r.requests ? peso(r.requests) : "—" }}</td>
                <td class="px-3 py-2 text-right tabular font-bold">{{ peso(r.total) }}</td>
                <td class="px-3 py-2 hidden sm:table-cell">
                  <div class="flex items-center gap-2">
                    <div class="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden">
                      <div class="h-full rounded-full" :class="deptColor(r.department).dot" :style="{ width: `${(r.total / max) * 100}%` }" />
                    </div>
                    <span class="text-[11px] text-gray-500 tabular w-8 text-right">{{ share(r.total) }}</span>
                  </div>
                </td>
              </tr>
              <tr v-if="open.has(r.department)" class="bg-gray-50/60">
                <td colspan="6" class="px-4 py-3">
                  <div class="grid md:grid-cols-3 gap-4 text-xs">
                    <div>
                      <p class="font-bold text-gray-700 mb-1">Regular activities</p>
                      <p v-if="!r.regular_rows.length" class="text-gray-400">None.</p>
                      <div v-for="x in r.regular_rows" :key="x.name" class="flex justify-between gap-2 py-0.5">
                        <span class="min-w-0"><span class="text-gray-800">{{ x.title }}</span> <span class="text-gray-400">· {{ x.repeat }} · {{ peso(x.per) }} × {{ x.occurrences }}</span></span>
                        <span class="tabular font-semibold shrink-0">{{ peso(x.amount) }}</span>
                      </div>
                    </div>
                    <div>
                      <p class="font-bold text-gray-700 mb-1">Planned events</p>
                      <p v-if="!r.event_rows.length" class="text-gray-400">None.</p>
                      <div v-for="x in r.event_rows" :key="x.name" class="flex justify-between gap-2 py-0.5">
                        <span class="min-w-0"><span class="text-gray-400 tabular">{{ x.start_date ? fmtDate(x.start_date) : "No date yet" }}</span> <span class="text-gray-800">{{ x.title }}</span> <span v-if="x.status !== 'Confirmed'" class="text-[10px] uppercase text-gray-400">{{ x.status }}</span></span>
                        <span class="tabular font-semibold shrink-0">{{ x.amount ? peso(x.amount) : "—" }}</span>
                      </div>
                    </div>
                    <div>
                      <p class="font-bold text-gray-700 mb-1">Budget requests</p>
                      <p v-if="!r.request_rows.length" class="text-gray-400">None.</p>
                      <div v-for="x in r.request_rows" :key="x.name" class="flex justify-between gap-2 py-0.5">
                        <span class="min-w-0 text-gray-800">{{ x.title }} <span class="text-[10px] uppercase text-gray-400">{{ x.status }}</span></span>
                        <span class="tabular font-semibold shrink-0">{{ peso(x.amount) }}</span>
                      </div>
                    </div>
                  </div>
                </td>
              </tr>
            </template>
            <tr class="border-t-2 border-gray-200 bg-gray-50 font-bold">
              <td class="px-3 py-2">Total</td>
              <td class="px-3 py-2 text-right tabular">{{ peso(data.totals.regular) }}</td>
              <td class="px-3 py-2 text-right tabular">{{ peso(data.totals.events) }}</td>
              <td class="px-3 py-2 text-right tabular">{{ peso(data.totals.requests) }}</td>
              <td class="px-3 py-2 text-right tabular">{{ peso(data.totals.total) }}</td>
              <td class="hidden sm:table-cell" />
            </tr>
          </tbody>
        </table>
      </div>

      <!-- All planned events -->
      <h2 class="text-sm font-bold text-gray-900 mb-2">Planned events · {{ peso(data.totals.events) }}</h2>
      <div class="bg-white rounded-2xl border border-gray-200 overflow-x-auto">
        <table class="min-w-full text-sm">
          <thead>
            <tr class="bg-gray-50 text-[11px] uppercase text-gray-500">
              <th class="text-left px-3 py-2">Date</th>
              <th class="text-left px-3 py-2">Event</th>
              <th class="text-left px-3 py-2">Department</th>
              <th class="text-left px-3 py-2">Status</th>
              <th class="text-right px-3 py-2">Cost</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!events.length"><td colspan="5" class="px-3 py-6 text-center text-gray-400">No planned events.</td></tr>
            <tr v-for="e in events" :key="e.name" class="border-t border-gray-100">
              <td class="px-3 py-2 whitespace-nowrap tabular text-gray-600">{{ e.start_date ? fmtDate(e.start_date, { weekday: "short", month: "short", day: "numeric" }) : "No date yet" }}<template v-if="e.end_date !== e.start_date"> – {{ fmtDate(e.end_date) }}</template></td>
              <td class="px-3 py-2 font-semibold text-gray-900">{{ e.title }}</td>
              <td class="px-3 py-2 whitespace-nowrap"><span class="inline-block w-2 h-2 rounded-full mr-1.5" :class="deptColor(e.department).dot" />{{ deptShort(e.department) }}</td>
              <td class="px-3 py-2 text-xs text-gray-500">{{ e.status }}</td>
              <td class="px-3 py-2 text-right tabular">{{ e.amount ? peso(e.amount) : "—" }}</td>
            </tr>
            <tr v-if="events.length" class="border-t-2 border-gray-200 bg-gray-50 font-bold">
              <td colspan="4" class="px-3 py-2">Total cost of planned events</td>
              <td class="px-3 py-2 text-right tabular">{{ peso(data.totals.events) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p class="text-[11px] text-gray-400 mt-2">Regular activities count active ones only (budget × times in the year). Planned events are the year's one-time calendar activities that aren't cancelled. Requests leave out declined ones.</p>
    </template>
  </div>
</template>
