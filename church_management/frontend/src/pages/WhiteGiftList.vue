<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import { usePersistedRef } from "@/composables/usePersistedRef";
import PageHeader from "@/components/PageHeader.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";
import AppButton from "@/components/AppButton.vue";
import YearSwitcher from "@/components/YearSwitcher.vue";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December", "No Month"];

const router = useRouter();
const nowYear = new Date().getFullYear();
const pickedYear = usePersistedRef("cm-whitegift-year", nowYear, "session");

const { data, isPending, error } = useQuery({
  key: () => ["white-gift-list", pickedYear.value],
  query: () => call("church_management.api.white_gift.get_list", { year: pickedYear.value }),
});

const year = computed({
  get: () => data.value?.year ?? pickedYear.value,
  set: (y) => (pickedYear.value = y),
});

function statusLabel(v) {
  return v === 1 ? "Submitted" : v === 2 ? "Cancelled" : "Draft";
}
function fmtDate(iso) {
  const d = new Date(iso + "T00:00:00");
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric", year: "numeric" });
}

// Per birth month: submitted counts, plus drafts shown separately (lighter bar)
// so a count that is still being checked doesn't leave the page at zero.
const months = computed(() => {
  const rows = MONTHS.map((m) => ({ month: m, total: 0, draft: 0, entries: 0 }));
  for (const r of data.value?.by_month || []) {
    const row = rows[MONTHS.indexOf(r.month)];
    if (!row) continue;
    if (r.docstatus === 0) row.draft += r.amount;
    else row.total += r.amount;
    row.entries += r.entries;
  }
  return rows;
});
const maxMonth = computed(() => Math.max(1, ...months.value.map((m) => m.total + m.draft)));
const sum = (rows, k) => rows.reduce((s, r) => s + (r[k] || 0), 0);
const submittedRows = computed(() => (data.value?.rows || []).filter((r) => r.docstatus === 1));
const draftRows = computed(() => (data.value?.rows || []).filter((r) => r.docstatus === 0));
const hasDrafts = computed(() => draftRows.value.length > 0);
const totals = computed(() => ({
  cash: sum(submittedRows.value, "total_cash"),
  cashless: sum(submittedRows.value, "total_cashless"),
  items: sum(submittedRows.value, "items_value"),
  entries: sum(submittedRows.value, "envelope_count"),
}));
const drafts = computed(() => ({
  cash: sum(draftRows.value, "total_cash"),
  cashless: sum(draftRows.value, "total_cashless"),
  items: sum(draftRows.value, "items_value"),
  entries: sum(draftRows.value, "envelope_count"),
}));
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <PageHeader title="White Gift" subtitle="Envelopes per birth month, gifts in kind, and the cash tally">
      <template #actions>
        <YearSwitcher v-if="data" v-model="year" :years="data.years" />
        <AppButton variant="outline" @click="router.push('/white-gift/projects')">Projects</AppButton>
        <AppButton @click="router.push('/white-gift/new')">New count</AppButton>
      </template>
    </PageHeader>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>

    <template v-else-if="data">
      <!-- Year totals -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
        <div class="col-span-2 bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] text-emerald-600 uppercase tracking-wide font-semibold">White Gift {{ data.year }}</p>
          <CurrencyDisplay :value="data.collected" size="lg" />
          <p class="text-xs text-gray-500 mt-1">
            Submitted counts only. This is the budget for the
            <RouterLink :to="{ path: '/white-gift/projects', query: { year: data.year + 1 } }" class="text-brand-700 font-semibold hover:underline">{{ data.year + 1 }} White Gift Projects</RouterLink>.
          </p>
          <div v-if="data.pending.count" class="mt-2 text-xs text-amber-800 bg-amber-50 ring-1 ring-amber-200 rounded-lg px-2.5 py-2">
            <CurrencyDisplay :value="data.pending.total" size="xs" weight="bold" /> is in
            {{ data.pending.count }} draft count{{ data.pending.count === 1 ? "" : "s" }}, not submitted yet, so it isn't counted above.
            Submit the count once it's checked to post it to the books.
            <RouterLink v-if="draftRows.length === 1" :to="`/white-gift/${encodeURIComponent(draftRows[0].name)}`" class="font-semibold underline">Open the draft →</RouterLink>
          </div>
        </div>
        <div class="bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] text-gray-500 uppercase tracking-wide font-semibold">Cash · Cashless</p>
          <CurrencyDisplay :value="totals.cash" />
          <div><CurrencyDisplay :value="totals.cashless" /></div>
          <p class="text-xs text-gray-400 mt-1">{{ totals.entries }} entries</p>
          <p v-if="hasDrafts" class="text-[11px] text-amber-700 mt-1">
            + draft <CurrencyDisplay :value="drafts.cash" size="xs" /> · <CurrencyDisplay :value="drafts.cashless" size="xs" /> ({{ drafts.entries }} entries)
          </p>
        </div>
        <div class="bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] text-gray-500 uppercase tracking-wide font-semibold">Items (est.)</p>
          <CurrencyDisplay :value="totals.items" />
          <p class="text-xs text-gray-400 mt-1">Not in the cash total</p>
          <p v-if="hasDrafts && drafts.items" class="text-[11px] text-amber-700 mt-1">+ draft <CurrencyDisplay :value="drafts.items" size="xs" /></p>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-5 gap-4">
        <!-- Counts -->
        <div class="lg:col-span-3 bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
          <div class="px-4 py-3 border-b border-gray-100">
            <h2 class="text-sm font-bold text-gray-800">Counts</h2>
          </div>
          <div v-if="!data.rows.length" class="p-8 text-center text-sm text-gray-500">
            No White Gift counted for {{ data.year }} yet.
            <div class="mt-3"><AppButton size="sm" @click="router.push('/white-gift/new')">Start a count</AppButton></div>
          </div>
          <ul v-else class="divide-y divide-gray-100">
            <li v-for="r in data.rows" :key="r.name">
              <RouterLink :to="`/white-gift/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-gray-50">
                <div class="flex-1 min-w-0">
                  <div class="flex items-center gap-2">
                    <span class="font-semibold text-gray-900 text-sm">{{ fmtDate(r.collection_date) }}</span>
                    <StatusBadge :status="statusLabel(r.docstatus)" />
                  </div>
                  <p class="text-xs text-gray-500 truncate">
                    {{ r.name }} · {{ r.envelope_count }} entries
                    <template v-if="r.items_value"> · items <CurrencyDisplay :value="r.items_value" size="xs" /></template>
                    <template v-if="r.docstatus === 0 && r.tally_total && r.difference"> · <span class="text-amber-700">tally off</span></template>
                  </p>
                </div>
                <CurrencyDisplay :value="r.total" weight="bold" :class="r.docstatus === 2 ? 'line-through opacity-50' : ''" />
              </RouterLink>
            </li>
          </ul>
        </div>

        <!-- Per birth month -->
        <div class="lg:col-span-2 bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
          <div class="px-4 py-3 border-b border-gray-100">
            <h2 class="text-sm font-bold text-gray-800">Per birth month</h2>
            <p v-if="hasDrafts" class="text-[11px] text-gray-500 mt-0.5">
              <span class="inline-block w-2 h-2 rounded-full bg-brand-500 align-middle" /> submitted
              <span class="inline-block w-2 h-2 rounded-full bg-amber-300 align-middle ml-2" /> draft
            </p>
          </div>
          <table class="w-full text-sm">
            <tbody>
              <tr v-for="m in months" :key="m.month" class="border-b border-gray-50 last:border-0">
                <td class="px-4 py-1.5 text-gray-600 w-24" :class="m.month === 'No Month' ? 'italic' : ''">{{ m.month === "No Month" ? "No month" : m.month.slice(0, 3) }}</td>
                <td class="py-1.5 w-full">
                  <div class="h-1.5 rounded-full bg-gray-100 overflow-hidden flex min-w-16">
                    <div class="h-full bg-brand-500 shrink-0" :style="{ width: (m.total / maxMonth) * 100 + '%' }" />
                    <div class="h-full bg-amber-300 shrink-0" :style="{ width: (m.draft / maxMonth) * 100 + '%' }" />
                  </div>
                </td>
                <td class="px-4 py-1.5 text-right tabular whitespace-nowrap">
                  <CurrencyDisplay :value="m.total + m.draft" :class="[m.total + m.draft ? '' : 'opacity-30', m.draft && !m.total ? 'text-amber-700' : '']" />
                  <span class="block text-[10px] text-gray-400">{{ m.entries }} entries<template v-if="m.draft"> · <span class="text-amber-700">{{ m.total ? "incl. draft" : "draft" }}</span></template></span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </div>
</template>
