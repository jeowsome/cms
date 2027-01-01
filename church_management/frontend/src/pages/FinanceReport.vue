<script setup>
import { computed, ref, watch } from "vue";
import { useQuery } from "@pinia/colada";
import { useElementSize } from "@vueuse/core";
import { call } from "@/composables/useFrappeApi";
import PageHeader from "@/components/PageHeader.vue";

const MAX_YEARS = 6;
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
// A year keeps its colour whichever years are chosen with it
const PALETTE = ["#008a17", "#ee7fac", "#f2a600", "#6a4ce2", "#f47230", "#257de0", "#00b894", "#ec4647"]; // neighbouring years stay apart for colour-blind readers
const colour = (year) => PALETTE[(year - 2021 + 800) % PALETTE.length];

const wanted = ref(null); // null: the server's choice, the last two complete years
const { data, error, refetch } = useQuery({
  key: () => ["finance-report", (wanted.value || ["latest"]).join("-")],
  query: () => call("church_management.api.finance_report.get", { years: wanted.value ? JSON.stringify(wanted.value) : null }),
  refetchOnWindowFocus: false,
});
// Totals of whole years, mostly from the printed reports; the rest of the page does not need them
const { data: wholeYears } = useQuery({ key: ["finance-report-whole-years"], query: () => call("church_management.api.printed_reports.get"), refetchOnWindowFocus: false });
const shown = ref(null); // the last answer stays while another year loads
watch(data, (d) => d && (shown.value = d), { immediate: true });
const chosen = computed(() => wanted.value || shown.value?.chosen || []);
const loading = computed(() => shown.value && chosen.value.join() !== shown.value.chosen.join());
function toggle(y) {
  const has = chosen.value.includes(y);
  if (has ? chosen.value.length === 1 : chosen.value.length >= MAX_YEARS) return;
  wanted.value = has ? chosen.value.filter((x) => x !== y) : [...chosen.value, y].sort((a, b) => a - b);
}

// ---------- which months count
const years = computed(() => shown.value?.data || []);
const isFull = (y, m, what) => y.months[m][what + "_cover"].state === "full";
const has = (y, m, what) => y.months[m][what + "_cover"].state !== "none";
const anyFull = (y, what) => y.months.some((_, m) => isFull(y, m, what));
/** Months complete in every chosen year; a year without a single complete
 *  month of something does not take part in that comparison. */
const common = computed(() => MONTHS.map((_, m) => m).filter((m) =>
  years.value.length && ["collections", "disbursements"].every((what) => years.value.every((y) => !anyFull(y, what) || isFull(y, m, what)))));
const sameOnly = ref(true);
const same = computed(() => sameOnly.value && common.value.length > 0);
const scope = computed(() => (same.value ? common.value : MONTHS.map((_, m) => m)));
function span(list) {
  const parts = [];
  for (const m of list) {
    const last = parts[parts.length - 1];
    if (last && last[1] === m - 1) last[1] = m;
    else parts.push([m, m]);
  }
  return parts.map(([a, b]) => (a === b ? MONTHS[a] : `${MONTHS[a]} to ${MONTHS[b]}`)).join(", ");
}
const gaps = computed(() => years.value.flatMap((y) => ["collections", "disbursements"].flatMap((what) => {
  const none = [], part = [];
  y.months.forEach((m, i) => {
    const c = m[what + "_cover"];
    if (c.state === "none") none.push(i);
    else if (c.state === "part") part.push(c.running ? `${MONTHS[i]} still running` : `${MONTHS[i]} ${c.recorded} of ${c.weeks} weeks`);
  });
  const text = [none.length === 12 ? "none recorded" : none.length ? `none for ${span(none)}` : "", ...part].filter(Boolean).join("; ");
  return text ? [`${y.year} ${what}: ${text}`] : [];
})));

// ---------- totals
const inScope = (y, what) => scope.value.filter((m) => has(y, m, what) && (!same.value || isFull(y, m, what)));
const sum = (y, months, get) => months.reduce((s, m) => s + (get(y.months[m]) || 0), 0);
const totals = computed(() => years.value.map((y, i, all) => {
  const c = inScope(y, "collections"), d = inScope(y, "disbursements");
  const row = {
    year: y.year, months: { collections: c.length, disbursements: d.length },
    collections: c.length ? sum(y, c, (m) => m.collections) : null,
    disbursements: d.length ? sum(y, d, (m) => m.disbursements) : null,
  };
  // Only fair when both cover the same, complete months
  row.net = c.length && c.join() === d.join() && c.every((m) => y.months[m].collections_cover.state === y.months[m].disbursements_cover.state) ? row.collections - row.disbursements : null;
  return row;
}));
const biggest = computed(() => Math.max(1, ...totals.value.flatMap((t) => [t.collections || 0, t.disbursements || 0])));
const biggestWhole = computed(() => Math.max(1, ...(wholeYears.value || []).flatMap((t) => [t.collected, t.spent])));
const previous = (i, what) => (same.value && i > 0 ? totals.value[i - 1][what] : null);

const whole = new Intl.NumberFormat("en-PH", { style: "currency", currency: "PHP", maximumFractionDigits: 0 });
const peso = (v) => (v === null || v === undefined ? "–" : whole.format(v).replace("-", "−"));
const pct = (now, then) => {
  if (!then || now === null) return "";
  const p = ((now - then) / then) * 100;
  return `${p >= 0 ? "▲" : "▼"} ${Math.abs(p).toFixed(Math.abs(p) < 10 ? 1 : 0)}%`;
};

// ---------- breakdown tables
function breakdown(what, field) {
  const cols = years.value.map((y) => ({ y, months: inScope(y, what) })).filter((c) => c.months.length);
  const names = [...new Set(cols.flatMap((c) => c.months.flatMap((m) => Object.keys(c.y.months[m][field]))))];
  const rows = names.map((name) => ({ name, values: cols.map((c) => sum(c.y, c.months, (m) => m[field][name])) })).filter((r) => r.values.some((v) => v));
  rows.sort((a, b) => b.values[b.values.length - 1] - a.values[a.values.length - 1]);
  return { years: cols.map((c) => c.y.year), rows, total: cols.map((c) => sum(c.y, c.months, (m) => m[what])) };
}
const tables = computed(() => [
  { title: "Collections by type", first: "Type", ...breakdown("collections", "by_type") },
  { title: "Disbursements by purpose", first: "Purpose", ...breakdown("disbursements", "by_purpose") },
]);
const change = (values) => (same.value && values.length > 1 ? values[values.length - 1] - values[values.length - 2] : null);
const signed = (v) => (v > 0 ? "+" : "") + peso(v);
const oldAndNew = computed(() => years.value.some((y) => y.year < 2026) && years.value.some((y) => y.year >= 2026));

// ---------- month by month
const MEASURES = [{ key: "collections", label: "Collections" }, { key: "disbursements", label: "Disbursements" }, { key: "net", label: "Left over" }];
const measure = ref("collections");
function point(y, m) {
  const c = y.months[m].collections_cover.state, d = y.months[m].disbursements_cover.state;
  if (measure.value === "net") return c === "full" && d === "full" ? { v: y.months[m].collections - y.months[m].disbursements, full: true } : null; // half a month would mislead
  const s = measure.value === "collections" ? c : d;
  return s === "none" ? null : { v: y.months[m][measure.value], full: s === "full" };
}
const box = ref(null);
const { width } = useElementSize(box);
const H = 260, TOP = 12, BOTTOM = 24, LEFT = 44, RIGHT = 10;
const series = computed(() => years.value.map((y) => ({ year: y.year, points: MONTHS.map((_, m) => point(y, m)) })));
const axis = computed(() => {
  const all = series.value.flatMap((s) => s.points.filter(Boolean).map((p) => p.v));
  const hi = Math.max(0, ...all), lo = Math.min(0, ...all), raw = (hi - lo || 1) / 4;
  const mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => s >= raw);
  const from = Math.floor(lo / step), to = Math.ceil(hi / step) || 1;
  return { lo: from * step, hi: to * step, ticks: Array.from({ length: to - from + 1 }, (_, i) => (from + i) * step) };
});
const slot = computed(() => Math.max(1, (width.value - LEFT - RIGHT) / 12));
const x = (m) => LEFT + slot.value * (m + 0.5);
const yOf = (v) => TOP + ((axis.value.hi - v) / (axis.value.hi - axis.value.lo)) * (H - TOP - BOTTOM);
const tick = (v) => (v === 0 ? "0" : `${v < 0 ? "−" : ""}${Math.abs(v) >= 1000 ? +(Math.abs(v) / 1000).toFixed(1) + "K" : Math.abs(v)}`);
const lines = computed(() => series.value.map((s) => ({
  ...s,
  segments: s.points.flatMap((p, m) => (m && p && s.points[m - 1] ? [{ m, x1: x(m - 1), y1: yOf(s.points[m - 1].v), x2: x(m), y2: yOf(p.v), dashed: !p.full || !s.points[m - 1].full }] : [])),
  dots: s.points.flatMap((p, m) => (p ? [{ m, cx: x(m), cy: yOf(p.v), full: p.full }] : [])),
})));
const hover = ref(null);
const hoverRows = computed(() => (hover.value === null ? [] : series.value.map((s) => ({ year: s.year, p: s.points[hover.value] })).reverse()));
const hasPart = computed(() => series.value.some((s) => s.points.some((p) => p && !p.full)));
const tipStyle = computed(() => {
  const left = x(hover.value ?? 0);
  return left > width.value / 2 ? { right: width.value - left + 12 + "px" } : { left: left + 12 + "px" };
});

const whiteGift = computed(() => years.value.map((y) => ({
  year: y.year, collected: y.white_gift_collected,
  spent: y.months.some((_, m) => has(y, m, "disbursements")) ? sum(y, MONTHS.map((_, m) => m), (m) => m.white_gift_spent) : null,
  partial: y.months.some((_, m) => !isFull(y, m, "disbursements")),
})));
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full text-gray-900">
    <PageHeader title="Finance Report" subtitle="Collections and disbursements, year against year. White Gift is shown on its own." />

    <div v-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm mb-4">{{ error.message }} <button class="underline" @click="refetch()">Try again</button></div>
    <div v-if="!shown && !error" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />

    <template v-if="shown">
      <!-- Filters -->
      <div class="flex flex-wrap items-center gap-x-5 gap-y-3 mb-3">
        <div class="flex flex-wrap gap-1.5" role="group" aria-label="Years to compare">
          <button v-for="y in [...shown.years].reverse()" :key="y" type="button"
                  class="inline-flex items-center gap-1.5 min-h-9 px-3 rounded-xl border text-sm font-semibold cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                  :class="chosen.includes(y) ? 'bg-white border-gray-400 text-gray-900' : 'bg-transparent border-gray-200 text-gray-500 hover:bg-white'"
                  :aria-pressed="chosen.includes(y)" @click="toggle(y)">
            <span class="w-3 h-3 rounded-full border-2" :style="{ borderColor: chosen.includes(y) ? colour(y) : '#d1d5db', background: chosen.includes(y) ? colour(y) : 'transparent' }" />{{ y }}
          </button>
        </div>
        <label class="inline-flex items-center gap-2 text-sm text-gray-700 cursor-pointer" :class="common.length ? '' : 'opacity-50'">
          <input v-model="sameOnly" type="checkbox" class="w-4 h-4" :disabled="!common.length" /> Compare the same months only
        </label>
      </div>
      <div class="mb-4 text-sm text-gray-600">
        <p v-if="same"><b class="text-gray-900">{{ common.length === 12 ? "January to December" : span(common) }}</b>: the months fully recorded in every chosen year.</p>
        <p v-else-if="!common.length">No month is fully recorded in every chosen year, so the totals cover different months.</p>
        <p v-else>Everything recorded. Years with missing months look smaller than they were.</p>
        <details v-if="gaps.length" class="mt-1">
          <summary class="cursor-pointer text-amber-800 font-medium">Missing records</summary>
          <ul class="mt-1 list-disc pl-5 space-y-0.5"><li v-for="g in gaps" :key="g">{{ g }}</li></ul>
        </details>
      </div>

      <div class="space-y-5 transition-opacity" :class="loading ? 'opacity-50' : ''">
        <!-- Totals -->
        <section class="bg-white rounded-2xl border border-gray-100 p-4">
          <div class="flex flex-wrap items-baseline justify-between gap-2 mb-3">
            <h2 class="text-sm font-bold">Year by year</h2>
            <p class="flex gap-4 text-xs text-gray-600">
              <span class="inline-flex items-center gap-1.5"><span class="w-3 h-3 rounded-sm bg-slate-700" />Collections</span>
              <span class="inline-flex items-center gap-1.5"><span class="w-3 h-3 rounded-sm bg-slate-400" />Disbursements</span>
            </p>
          </div>
          <div v-for="(t, i) in totals" :key="t.year" class="grid grid-cols-[2.75rem_1fr] sm:grid-cols-[2.75rem_1fr_9rem] gap-x-3 gap-y-1 py-3 border-t border-gray-50 first-of-type:border-0">
            <p class="text-sm font-bold row-span-2 sm:row-span-1">{{ t.year }}</p>
            <div class="space-y-1.5 min-w-0">
              <div v-for="what in ['collections', 'disbursements']" :key="what" class="flex items-center gap-2 text-sm">
                <template v-if="t[what] !== null">
                  <div class="flex-1 min-w-0"><div class="h-4 rounded-r" :class="what === 'collections' ? 'bg-slate-700' : 'bg-slate-400'" :style="{ width: Math.max(0.5, (t[what] / biggest) * 100) + '%' }" :title="`${t.year} ${what}: ${peso(t[what])}`" /></div>
                  <p class="w-36 sm:w-44 shrink-0 flex items-baseline justify-end whitespace-nowrap tabular-nums"><span class="font-semibold">{{ peso(t[what]) }}</span>
                    <span class="w-14 text-right text-xs text-gray-600">{{ previous(i, what) !== null ? pct(t[what], previous(i, what)) : !same && t.months[what] < 12 ? `${t.months[what]} mo.` : "" }}</span></p>
                </template>
                <p v-else class="text-xs text-gray-500">{{ what === "collections" ? "Collections" : "Disbursements" }}: {{ same ? "no complete month" : "not recorded" }}</p>
              </div>
            </div>
            <p class="text-xs text-gray-600 sm:text-right sm:self-center">
              <template v-if="t.net !== null">{{ t.net >= 0 ? "Left over" : "Short by" }} <b class="text-sm text-gray-900 tabular-nums sm:block">{{ peso(Math.abs(t.net)) }}</b></template>
            </p>
          </div>
        </section>

        <!-- Months -->
        <section class="bg-white rounded-2xl border border-gray-100 p-4">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
            <h2 class="text-sm font-bold">Month by month</h2>
            <div class="inline-flex p-1 rounded-xl bg-gray-100 text-sm font-medium" role="group" aria-label="What to show">
              <button v-for="o in MEASURES" :key="o.key" type="button" class="px-2.5 sm:px-3 py-1.5 rounded-lg cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                      :class="measure === o.key ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-600 hover:text-gray-900'" :aria-pressed="measure === o.key" @click="measure = o.key">{{ o.label }}</button>
            </div>
          </div>
          <p class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-600 mb-1">
            <span v-for="s in series" :key="s.year" class="inline-flex items-center gap-1.5"><span class="w-4 h-0.5 rounded" :style="{ background: colour(s.year) }" />{{ s.year }}</span>
            <span v-if="hasPart">Dashed: partly recorded month</span>
            <span v-if="same && common.length < 12">Grey: not compared</span>
          </p>
          <div ref="box" class="relative" @pointerleave="hover = null">
            <svg v-if="width" :width="width" :height="H" class="block" role="img" :aria-label="`${MEASURES.find((o) => o.key === measure).label} per month for ${chosen.join(', ')}. The figures are in the table below.`">
              <template v-if="same"><rect v-for="m in MONTHS.keys()" v-show="!common.includes(m)" :key="'g' + m" :x="x(m) - slot / 2" :y="TOP" :width="slot" :height="H - TOP - BOTTOM" fill="#f3f4f6" /></template>
              <g v-for="t in axis.ticks" :key="t">
                <line :x1="LEFT" :x2="width - RIGHT" :y1="yOf(t)" :y2="yOf(t)" :stroke="t === 0 ? '#9ca3af' : '#e5e7eb'" stroke-width="1" />
                <text :x="LEFT - 6" :y="yOf(t) + 3.5" text-anchor="end" font-size="11" fill="#6b7280">{{ tick(t) }}</text>
              </g>
              <text v-for="(n, m) in MONTHS" :key="n" :x="x(m)" :y="H - 7" text-anchor="middle" font-size="11" :fill="hover === m ? '#111827' : '#6b7280'">{{ slot < 34 ? n[0] : n.slice(0, 3) }}</text>
              <line v-if="hover !== null" :x1="x(hover)" :x2="x(hover)" :y1="TOP" :y2="H - BOTTOM" stroke="#9ca3af" stroke-width="1" />
              <g v-for="l in lines" :key="l.year">
                <line v-for="s in l.segments" :key="s.m" :x1="s.x1" :y1="s.y1" :x2="s.x2" :y2="s.y2" :stroke="colour(l.year)" stroke-width="2" stroke-linecap="round" :stroke-dasharray="s.dashed ? '3 5' : null" />
                <circle v-for="d in l.dots" :key="d.m" :cx="d.cx" :cy="d.cy" :r="hover === d.m ? 5 : 4" :fill="d.full ? colour(l.year) : '#fff'" :stroke="d.full ? '#fff' : colour(l.year)" stroke-width="2" />
              </g>
              <rect v-for="(n, m) in MONTHS" :key="'h' + n" :x="x(m) - slot / 2" :y="0" :width="slot" :height="H" fill="transparent" tabindex="0" :aria-label="n" class="outline-none"
                    @pointerenter="hover = m" @pointerdown="hover = m" @focus="hover = m" @blur="hover = null" />
            </svg>
            <div v-if="hover !== null" class="pointer-events-none absolute top-2 z-10 rounded-xl border border-gray-200 bg-white shadow-lg px-3 py-2 text-xs" :style="tipStyle">
              <p class="font-semibold text-gray-600 mb-1">{{ MONTHS[hover] }}</p>
              <p v-for="r in hoverRows" :key="r.year" class="flex items-center gap-2 whitespace-nowrap">
                <span class="w-3 h-0.5 rounded" :style="{ background: colour(r.year) }" />
                <b class="tabular-nums text-sm">{{ r.p ? peso(r.p.v) : measure === "net" ? "Not complete" : "Not recorded" }}</b><span class="text-gray-600">{{ r.year }}{{ r.p && !r.p.full ? ", partly recorded" : "" }}</span>
              </p>
            </div>
          </div>
          <details class="mt-2 text-sm">
            <summary class="cursor-pointer font-semibold text-gray-700">Show as a table</summary>
            <div class="overflow-x-auto">
              <table class="mt-2 w-full text-xs tabular-nums">
                <thead><tr class="border-b border-gray-100 text-gray-600"><th class="py-2 pr-2 text-left font-semibold">Month</th><th v-for="s in series" :key="s.year" class="py-2 pl-3 text-right font-semibold">{{ s.year }}</th></tr></thead>
                <tbody class="divide-y divide-gray-50">
                  <tr v-for="(n, m) in MONTHS" :key="n"><td class="py-1.5 pr-2">{{ n }}</td>
                    <td v-for="s in series" :key="s.year" class="py-1.5 pl-3 text-right whitespace-nowrap">{{ s.points[m] ? peso(s.points[m].v) + (s.points[m].full ? "" : "*") : "–" }}</td></tr>
                </tbody>
              </table>
            </div>
            <p v-if="hasPart" class="mt-1 text-xs text-gray-500">* partly recorded</p>
          </details>
        </section>

        <!-- Breakdowns -->
        <section v-for="t in tables" v-show="t.rows.length" :key="t.title" class="bg-white rounded-2xl border border-gray-100 p-4">
          <h2 class="text-sm font-bold mb-1">{{ t.title }}</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-sm tabular-nums">
              <thead><tr class="border-b border-gray-100 text-xs text-gray-600">
                <th class="py-2 pr-2 text-left font-semibold">{{ t.first }}</th><th v-for="y in t.years" :key="y" class="py-2 pl-3 text-right font-semibold">{{ y }}</th>
                <th v-if="same && t.years.length > 1" class="py-2 pl-3 text-right font-semibold whitespace-nowrap">Change from {{ t.years[t.years.length - 2] }}</th>
              </tr></thead>
              <tbody class="divide-y divide-gray-50">
                <tr v-for="r in t.rows" :key="r.name"><td class="py-1.5 pr-2">{{ r.name }}</td>
                  <td v-for="(v, i) in r.values" :key="i" class="py-1.5 pl-3 text-right whitespace-nowrap">{{ v ? peso(v) : "–" }}</td>
                  <td v-if="change(r.values) !== null" class="py-1.5 pl-3 text-right whitespace-nowrap text-gray-600">{{ signed(change(r.values)) }}</td></tr>
              </tbody>
              <tfoot><tr class="border-t border-gray-200 font-bold"><td class="py-2 pr-2">Total</td>
                <td v-for="(v, i) in t.total" :key="i" class="py-2 pl-3 text-right whitespace-nowrap">{{ peso(v) }}</td>
                <td v-if="change(t.total) !== null" class="py-2 pl-3 text-right whitespace-nowrap">{{ signed(change(t.total)) }}</td></tr></tfoot>
            </table>
          </div>
          <p v-if="t.first === 'Type' && oldAndNew" class="mt-2 text-xs text-gray-500">Department donations to the funds are in the books only since 2026.</p>
        </section>

        <!-- White Gift -->
        <section class="bg-white rounded-2xl border border-gray-100 p-4">
          <h2 class="text-sm font-bold">White Gift</h2>
          <p class="text-xs text-gray-500 mb-1">Whole years. Collected at the end of a year for the next year's projects, and not part of the figures above.</p>
          <table class="w-full text-sm tabular-nums">
            <thead><tr class="border-b border-gray-100 text-xs text-gray-600"><th class="py-2 text-left font-semibold">Year</th><th class="py-2 text-right font-semibold">Collected</th><th class="py-2 text-right font-semibold">Spent</th></tr></thead>
            <tbody class="divide-y divide-gray-50"><tr v-for="w in whiteGift" :key="w.year"><td class="py-1.5">{{ w.year }}</td>
              <td class="py-1.5 text-right">{{ w.collected ? peso(w.collected) : "Not recorded" }}</td>
              <td class="py-1.5 text-right">{{ w.spent === null ? "Not recorded" : peso(w.spent) }}<span v-if="w.spent !== null && w.partial" class="text-xs text-gray-500"> so far recorded</span></td></tr></tbody>
          </table>
        </section>

        <!-- Whole years -->
        <section v-if="wholeYears?.length" class="bg-white rounded-2xl border border-gray-100 p-4">
          <div class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <h2 class="text-sm font-bold">Whole years, from the printed reports</h2>
            <p class="flex gap-4 text-xs text-gray-600">
              <span class="inline-flex items-center gap-1.5"><span class="w-3 h-3 rounded-sm bg-slate-700" />Collected</span>
              <span class="inline-flex items-center gap-1.5"><span class="w-3 h-3 rounded-sm bg-slate-400" />Spent</span>
            </p>
          </div>
          <p class="text-xs text-gray-500 mt-1 mb-2">As printed, with White Gift, mission donations and miscellaneous collections included. The figures above come from the system's own records, so they can differ. Years marked System have no printed report here yet.</p>
          <div v-for="t in wholeYears" :key="t.year" class="grid grid-cols-[3.5rem_1fr] sm:grid-cols-[3.5rem_1fr_9rem] gap-x-3 gap-y-1 py-2.5 border-t border-gray-50">
            <p class="text-sm font-bold row-span-2 sm:row-span-1">{{ t.year }}<span v-if="!t.source" class="block text-xs font-normal text-gray-500">System</span></p>
            <div class="space-y-1 min-w-0">
              <div v-for="what in ['collected', 'spent']" :key="what" class="flex items-center gap-2 text-sm">
                <div class="flex-1 min-w-0"><div class="h-3 rounded-r" :class="what === 'collected' ? 'bg-slate-700' : 'bg-slate-400'" :style="{ width: (t[what] / biggestWhole) * 100 + '%' }" :title="`${t.year} ${what}: ${peso(t[what])}`" /></div>
                <p class="w-24 shrink-0 text-right whitespace-nowrap tabular-nums font-semibold">{{ peso(t[what]) }}</p>
              </div>
            </div>
            <p class="text-xs text-gray-600 sm:text-right sm:self-center">{{ t.left >= 0 ? "Left over" : "Short by" }} <b class="text-sm text-gray-900 tabular-nums sm:block">{{ peso(Math.abs(t.left)) }}</b></p>
          </div>
          <details class="mt-2 text-sm">
            <summary class="cursor-pointer font-semibold text-gray-700">Show as a table, with White Gift</summary>
            <div class="overflow-x-auto">
              <table class="mt-2 w-full text-xs tabular-nums">
                <thead><tr class="border-b border-gray-100 text-gray-600"><th class="py-2 pr-2 text-left font-semibold">Year</th><th v-for="h in ['Collected', 'of it, White Gift', 'Spent', 'Left over']" :key="h" class="py-2 pl-3 text-right font-semibold whitespace-nowrap">{{ h }}</th><th class="py-2 pl-3 text-left font-semibold">From</th></tr></thead>
                <tbody class="divide-y divide-gray-50">
                  <tr v-for="t in wholeYears" :key="t.year"><td class="py-1.5 pr-2">{{ t.year }}</td>
                    <td v-for="k in ['collected', 'white_gift', 'spent', 'left']" :key="k" class="py-1.5 pl-3 text-right whitespace-nowrap">{{ peso(t[k]) }}</td>
                    <td class="py-1.5 pl-3 whitespace-nowrap text-gray-600">{{ t.source || "This system" }}</td></tr>
                </tbody>
              </table>
            </div>
          </details>
        </section>
      </div>
    </template>
  </div>
</template>
