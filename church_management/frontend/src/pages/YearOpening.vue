<script setup>
import { computed, ref, watch } from "vue";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import PageHeader from "@/components/PageHeader.vue";
import AppButton from "@/components/AppButton.vue";
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";
import YearSwitcher from "@/components/YearSwitcher.vue";

const picked = ref(null);
const { data, isPending, error, refetch } = useQuery({
  key: () => ["year-opening", picked.value || "current"],
  query: () => call("church_management.api.year_opening.get", { year: picked.value }),
  refetchOnWindowFocus: false, // would wipe amounts being typed
});
const year = computed({ get: () => data.value?.year, set: (y) => (picked.value = y) });

const ORDER = ["General", "Mission", "Benevolence", "White Gift"];
const rows = ref([]);
const counted = ref({ cash: 0, gcash: 0 });
const notes = ref("");
const current = ref(null); // the server's latest answer, also after saving
function load(d) {
  current.value = d;
  rows.value = ORDER.map((f) => ({ ...d.funds.find((r) => r.fund === f) }));
  counted.value = { cash: d.general_cash_counted, gcash: d.gcash_counted };
  notes.value = d.notes;
}
watch(data, (d) => d && load(d), { immediate: true });

const num = (v) => Number(v) || 0;
const cents = (v) => Math.round(v * 100) / 100;
const total = (r) => cents(num(r.cash) + num(r.cashless));
const diff = (r) => cents(total(r) - r.books);
const needsReason = (r) => Math.abs(diff(r)) >= 1;
const isConfirmed = computed(() => current.value?.status === "Confirmed");
const startsWith = (r) => total(r) + (r.fund === "White Gift" ? current.value.white_gift_collected : 0);
const grand = computed(() => rows.value.reduce((s, r) => s + startsWith(r), 0));
const cashGap = computed(() => (num(counted.value.cash) ? cents(num(counted.value.cash) - num(rows.value.find((r) => r.fund === "General")?.cash)) : 0));
const gcashGap = computed(() => (num(counted.value.gcash) ? cents(num(counted.value.gcash) - rows.value.reduce((s, r) => s + num(r.cashless), 0)) : 0));
// Last year was corrected after the opening was confirmed
const moved = computed(() => (isConfirmed.value ? rows.value.filter((r) => Math.abs(r.books - r.books_when_confirmed) >= 0.005) : []));
const missing = computed(() => rows.value.filter((r) => needsReason(r) && (r.reason || "").trim().length < 5));

const busy = ref("");
const message = ref("");
const reopening = ref(false);
const reopenReason = ref("");
async function run(what, fn) {
  busy.value = what;
  message.value = "";
  try {
    load(await fn());
    return true;
  } catch (e) {
    message.value = e.messages?.[0] || e.message;
    return false;
  } finally {
    busy.value = "";
  }
}
const save = () =>
  call("church_management.api.year_opening.save", {
    year: year.value, notes: notes.value, general_cash_counted: num(counted.value.cash), gcash_counted: num(counted.value.gcash),
    funds: JSON.stringify(rows.value.map((r) => ({ fund: r.fund, cash: num(r.cash), cashless: num(r.cashless), reason: r.reason }))),
  });
const saveDraft = () => run("save", save);
const confirmIt = () => run("confirm", async () => {
  await save();
  return call("church_management.api.year_opening.confirm", { year: year.value });
});
async function reopen() {
  if (await run("reopen", () => call("church_management.api.year_opening.reopen", { year: year.value, reason: reopenReason.value }))) {
    reopening.value = false;
    reopenReason.value = "";
  }
}
const when = (ts) => (ts ? new Date(ts.replace(" ", "T")).toLocaleString("en-PH", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" }) : "");
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <PageHeader title="Year Opening" :subtitle="year ? `What each fund starts ${year} with` : ''">
      <template #actions><YearSwitcher v-if="data" v-model="year" :years="data.years" /></template>
    </PageHeader>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }} <button class="underline" @click="refetch()">Try again</button></div>

    <template v-else-if="current">
      <div class="mb-4 rounded-2xl border p-4 text-sm" :class="isConfirmed ? 'bg-emerald-50 border-emerald-200 text-emerald-900' : 'bg-amber-50 border-amber-200 text-amber-900'">
        <template v-if="isConfirmed"><b>Confirmed</b> by {{ current.confirmed_by }}, {{ when(current.confirmed_on) }}. {{ year }} starts with these amounts, even if {{ year - 1 }} is corrected later.</template>
        <template v-else><b>{{ current.status === "Draft" ? "Draft, not confirmed yet." : "Not declared yet." }}</b> Until it is confirmed, {{ year }} starts with what the books carried over.</template>
      </div>
      <div v-if="moved.length" class="mb-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        {{ year - 1 }} was corrected after this was confirmed. The books now say:
        <span v-for="(r, i) in moved" :key="r.fund">{{ i ? ", " : " " }}{{ r.fund }} <CurrencyDisplay :value="r.books" /></span>.
        The confirmed amounts stay as they are; reopen to change them.
      </div>

      <div class="space-y-3">
        <div v-for="r in rows" :key="r.fund" class="bg-white rounded-2xl border border-gray-100 p-4">
          <div class="flex flex-wrap items-baseline justify-between gap-x-3 mb-3">
            <h3 class="text-sm font-bold text-gray-900">{{ r.fund }} Fund<span v-if="r.fund === 'White Gift'" class="font-normal text-gray-500">, left from {{ year - 2 }} and earlier</span></h3>
            <p class="text-xs text-gray-500">In the books: <CurrencyDisplay :value="r.books" size="xs" weight="bold" /> (cash <CurrencyDisplay :value="r.books_cash" size="xs" />, cashless <CurrencyDisplay :value="r.books_cashless" size="xs" />)</p>
          </div>
          <div class="grid grid-cols-2 sm:grid-cols-3 gap-3 items-end">
            <label class="block">
              <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Cash</span>
              <input v-model="r.cash" type="number" step="0.01" inputmode="decimal" class="cm-field" :disabled="isConfirmed" />
            </label>
            <label class="block">
              <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Cashless</span>
              <input v-model="r.cashless" type="number" step="0.01" inputmode="decimal" class="cm-field" :disabled="isConfirmed" />
            </label>
            <div class="col-span-2 sm:col-span-1 sm:text-right">
              <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide">Beginning balance</span>
              <CurrencyDisplay :value="total(r)" size="lg" />
              <p v-if="diff(r)" class="text-xs text-gray-500"><CurrencyDisplay :value="Math.abs(diff(r))" size="xs" /> {{ diff(r) > 0 ? "more" : "less" }} than the books</p>
            </div>
          </div>
          <label v-if="needsReason(r) || r.reason" class="block mt-3">
            <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Why it differs from the books</span>
            <input v-model="r.reason" type="text" class="cm-field" :disabled="isConfirmed" />
          </label>
          <dl v-if="r.fund === 'White Gift'" class="mt-3 pt-3 border-t border-dashed border-gray-100 text-sm space-y-1">
            <div class="flex justify-between"><dt class="text-gray-500">+ White Gift collected in {{ year - 1 }}</dt><dd><CurrencyDisplay :value="current.white_gift_collected" /></dd></div>
            <div class="flex justify-between font-semibold"><dt>White Gift for {{ year }}</dt><dd><CurrencyDisplay :value="startsWith(r)" weight="bold" /></dd></div>
          </dl>
        </div>

        <div class="bg-white rounded-2xl border border-gray-100 p-4 flex items-center justify-between">
          <span class="text-sm font-bold text-gray-900">All funds, January 1, {{ year }}</span><CurrencyDisplay :value="grand" size="lg" />
        </div>

        <div class="bg-white rounded-2xl border border-gray-100 p-4">
          <h3 class="text-sm font-bold text-gray-900">Counted money</h3>
          <p class="text-xs text-gray-500 mt-0.5 mb-3">What was actually counted. Anything above the declared balances is kept here as a discrepancy and is part of no fund.</p>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block">
                <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Cash on hand</span>
                <input v-model="counted.cash" type="number" step="0.01" inputmode="decimal" class="cm-field" :disabled="isConfirmed" />
              </label>
              <p v-if="num(counted.cash)" class="flex justify-between gap-2 text-xs text-gray-500 mt-1.5"><span>Discrepancy, after the General fund's cash</span><CurrencyDisplay :value="cashGap" size="xs" weight="bold" /></p>
            </div>
            <div>
              <label class="block">
                <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">GCash</span>
                <input v-model="counted.gcash" type="number" step="0.01" inputmode="decimal" class="cm-field" :disabled="isConfirmed" />
              </label>
              <p v-if="num(counted.gcash)" class="flex justify-between gap-2 text-xs text-gray-500 mt-1.5"><span>Discrepancy, after the cashless balances</span><CurrencyDisplay :value="gcashGap" size="xs" weight="bold" /></p>
            </div>
          </div>
          <label class="block mt-3">
            <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Notes</span>
            <textarea v-model="notes" rows="2" class="cm-field resize-y text-sm" :disabled="isConfirmed" />
          </label>
        </div>
      </div>

      <div v-if="message" role="alert" class="mt-4 p-3 bg-red-50 text-red-700 rounded-xl text-sm">{{ message }}</div>
      <p v-if="!isConfirmed && missing.length" class="mt-4 text-sm text-amber-800">Say why it differs from the books: {{ missing.map((r) => r.fund).join(", ") }}.</p>

      <div v-if="!isConfirmed" class="flex justify-end gap-2 mt-4">
        <AppButton variant="outline" :loading="busy === 'save'" :disabled="!!busy" @click="saveDraft">Save draft</AppButton>
        <AppButton :loading="busy === 'confirm'" :disabled="!!busy || !!missing.length" @click="confirmIt">Confirm {{ year }} balances</AppButton>
      </div>
      <div v-else class="mt-4">
        <div v-if="reopening" class="bg-white rounded-2xl border border-gray-100 p-4">
          <label class="block">
            <span class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Reason for reopening</span>
            <input v-model="reopenReason" type="text" class="cm-field" />
          </label>
          <div class="flex justify-end gap-2 mt-3">
            <AppButton variant="ghost" @click="reopening = false">Cancel</AppButton>
            <AppButton :loading="busy === 'reopen'" :disabled="reopenReason.trim().length < 5" @click="reopen">Reopen</AppButton>
          </div>
        </div>
        <div v-else class="flex justify-end"><AppButton variant="outline" @click="reopening = true">Reopen to change</AppButton></div>
      </div>

      <div v-if="current.history.length" class="mt-6 bg-white rounded-2xl border border-gray-100 p-4">
        <h3 class="text-sm font-bold text-gray-900 mb-2">History</h3>
        <div v-for="h in current.history" :key="h.name" class="py-2 border-t border-gray-50 first:border-0 text-sm">
          <p class="flex justify-between gap-2"><b>{{ h.action }}</b><span class="text-xs text-gray-400">{{ h.user_name }}, {{ when(h.timestamp) }}</span></p>
          <p v-if="h.reason" class="text-gray-700">{{ h.reason }}</p>
          <p class="text-xs text-gray-500 whitespace-pre-line">{{ h.summary }}</p>
        </div>
      </div>
    </template>
  </div>
</template>
