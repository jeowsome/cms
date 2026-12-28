<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { useUnsaved } from "@/utils/unsaved";
import { useQuery, useQueryCache } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import PageHeader from "@/components/PageHeader.vue";
import AppButton from "@/components/AppButton.vue";
import StatusBadge from "@/components/StatusBadge.vue";
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";
import MathInput from "@/components/MathInput.vue";
import WgModal from "@/components/whitegift/WgModal.vue";
import WgUnitPicker from "@/components/whitegift/WgUnitPicker.vue";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
// Envelopes without a birth month written on them
const NO_MONTH = "No Month";
const ENTRY_MONTHS = [...MONTHS, NO_MONTH];
// ₱20 has a coin variant; 10/5/1/0.25 are always coins (same as Collections)
const COIN_DENOMS = new Set(["10", "5", "1", "0.25"]);

const route = useRoute();
const router = useRouter();
const queryCache = useQueryCache();
const isNew = computed(() => route.params.name === "new");

const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

const form = reactive({
  name: null,
  docstatus: 0,
  collection_date: today(),
  remarks: "",
  journal_entry: null,
  amended_from: null,
  white_gift_entry: [],
  other_items: [],
  collection_tally: [],
});
const meta = ref({ cancel_reason: null, amended_by: null });
const readOnly = computed(() => form.docstatus !== 0);
const dirty = ref(false);
const saving = ref(false);
const submitting = ref(false);
const errorMsg = ref("");
const activeTab = ref("envelopes");
const confirm = ref(null); // "submit" | "delete" | "correct"
const correctReason = ref("");

let uid = 0;
const blankEntry = (month = "") => ({ _key: ++uid, month, amount: 0, mode: "Cash" });
const blankItem = () => ({ _key: ++uid, item: "", quantity: 1, unit: "", estimated_value: 0, month: "", remarks: "" });

const { data: detail, error: loadError, isPending: loading } = useQuery({
  key: () => ["white-gift", route.params.name],
  query: () => call("church_management.api.white_gift.get_detail", { name: route.params.name }),
  enabled: () => !isNew.value,
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
});
const { data: defaults } = useQuery({
  key: ["white-gift-defaults"],
  query: () => call("church_management.api.white_gift.get_new_defaults"),
  staleTime: 30 * 60 * 1000,
});

// Every denomination gets a tally row; saved quantities are merged in
function tallyRows(saved = []) {
  const byDenom = new Map(saved.map((r) => [String(r.denum_name), r]));
  return (defaults.value?.denominations || []).map((d) => {
    const s = byDenom.get(String(d.denum_name)) || {};
    const row = { denum_name: d.denum_name, denomination: d.denomination, quantity: s.quantity || 0, quantity_coins: s.quantity_coins || 0 };
    row.total = row.denomination * (row.quantity + row.quantity_coins);
    return row;
  });
}

function hydrate(doc) {
  Object.assign(form, {
    name: doc?.name || null,
    docstatus: doc?.docstatus || 0,
    collection_date: doc?.collection_date || today(),
    remarks: doc?.remarks || "",
    journal_entry: doc?.journal_entry || null,
    amended_from: doc?.amended_from || null,
    white_gift_entry: (doc?.white_gift_entry || []).map((r) => ({ _key: ++uid, month: r.month, amount: r.amount, mode: r.mode || "Cash" })),
    other_items: (doc?.other_items || []).map((r) => ({ _key: ++uid, ...r })),
    collection_tally: tallyRows(doc?.collection_tally || []),
  });
  meta.value = { cancel_reason: doc?.cancel_reason, amended_by: doc?.amended_by };
  if (!readOnly.value && !form.white_gift_entry.length) form.white_gift_entry.push(blankEntry());
  nextTick(() => (dirty.value = false));
}

watch([detail, defaults, isNew], () => {
  if (!defaults.value) return;
  if (isNew.value) {
    if (!form.collection_tally.length || form.name) hydrate(null);
  } else if (detail.value) {
    hydrate(detail.value);
  }
}, { immediate: true });

watch(() => [form.collection_date, form.remarks, form.white_gift_entry, form.other_items, form.collection_tally], () => {
  dirty.value = true;
}, { deep: true });

// ---------------------------------------------------------------------------
// Totals (the server recomputes the same on save)
// ---------------------------------------------------------------------------
const entries = computed(() => form.white_gift_entry.filter((r) => r.amount));
const cash = computed(() => entries.value.filter((r) => r.mode !== "Cashless").reduce((s, r) => s + r.amount, 0));
const cashless = computed(() => entries.value.filter((r) => r.mode === "Cashless").reduce((s, r) => s + r.amount, 0));
const total = computed(() => cash.value + cashless.value);
// Custom units typed on this count are offered on the other item lines too
const usedUnits = computed(() => form.other_items.map((r) => r.unit).filter(Boolean));
const itemsValue = computed(() => form.other_items.reduce((s, r) => s + (Number(r.estimated_value) || 0), 0));
const tallyTotal = computed(() => form.collection_tally.reduce((s, r) => s + (r.total || 0), 0));
const tallyDiff = computed(() => Math.round((tallyTotal.value - cash.value) * 100) / 100);
const tallyBalanced = computed(() => tallyDiff.value === 0 && (tallyTotal.value > 0 || cash.value === 0));
const missingMonth = computed(() => form.white_gift_entry.some((r) => r.amount && !r.month));

const perMonth = computed(() =>
  ENTRY_MONTHS.map((m) => {
    const rows = entries.value.filter((r) => r.month === m);
    return { month: m, count: rows.length, total: rows.reduce((s, r) => s + r.amount, 0) };
  })
);

function onTallyQty(row) {
  row.total = (row.denomination || 0) * ((Number(row.quantity) || 0) + (Number(row.quantity_coins) || 0));
}

// ---------------------------------------------------------------------------
// Envelope entry: Tab out of the last amount opens the next row with the same
// month (envelopes are usually sorted by month), focused on the amount.
// ---------------------------------------------------------------------------
const rowEls = ref({});
function addEntry(month = "") {
  const row = blankEntry(month);
  form.white_gift_entry.push(row);
  nextTick(() => rowEls.value[row._key]?.querySelector(month ? "input" : "select")?.focus());
}
function onAmountTab(e, idx) {
  if (e.shiftKey || idx !== form.white_gift_entry.length - 1) return;
  const row = form.white_gift_entry[idx];
  if (!row.amount) return;
  e.preventDefault();
  // Let MathInput evaluate on blur first
  e.target.blur();
  nextTick(() => addEntry(row.month));
}
function removeEntry(idx) {
  form.white_gift_entry.splice(idx, 1);
  if (!form.white_gift_entry.length) form.white_gift_entry.push(blankEntry());
}

// ---------------------------------------------------------------------------
// Save / submit / delete / correct
// ---------------------------------------------------------------------------
function payload() {
  return {
    name: form.name,
    collection_date: form.collection_date,
    remarks: form.remarks,
    white_gift_entry: form.white_gift_entry.map(({ month, amount, mode }) => ({ month, amount, mode })),
    other_items: form.other_items.map(({ _key, name, ...r }) => r),
    collection_tally: form.collection_tally.map(({ denum_name, denomination, quantity, quantity_coins }) => ({ denum_name, denomination, quantity, quantity_coins })),
  };
}

function fail(e) {
  errorMsg.value = e.messages?.[0] || e.message || "Something went wrong.";
}

async function save() {
  if (readOnly.value || saving.value) return;
  errorMsg.value = "";
  saving.value = true;
  try {
    const doc = await call("church_management.api.white_gift.save", { doc: payload() });
    const wasNew = !form.name;
    hydrate({ ...doc, ...meta.value });
    queryCache.invalidateQueries({ key: ["white-gift-list"] });
    if (wasNew) router.replace(`/white-gift/${encodeURIComponent(doc.name)}`);
    else queryCache.setQueryData(["white-gift", doc.name], doc);
    return true;
  } catch (e) {
    fail(e);
    return false;
  } finally {
    saving.value = false;
  }
}

async function submit() {
  confirm.value = null;
  if (dirty.value && !(await save())) return;
  submitting.value = true;
  errorMsg.value = "";
  try {
    const doc = await call("church_management.api.white_gift.submit", { name: form.name });
    hydrate(doc);
    queryCache.invalidateQueries({ key: ["white-gift-list"] });
    queryCache.invalidateQueries({ key: ["white-gift", doc.name] });
  } catch (e) {
    fail(e);
  } finally {
    submitting.value = false;
  }
}

async function remove() {
  confirm.value = null;
  if (!form.name) {
    dirty.value = false;
    return router.push("/white-gift");
  }
  try {
    await call("church_management.api.white_gift.delete", { name: form.name });
    dirty.value = false;
    queryCache.invalidateQueries({ key: ["white-gift-list"] });
    router.push("/white-gift");
  } catch (e) {
    fail(e);
  }
}

async function correct() {
  try {
    const res = await call("church_management.api.white_gift.cancel_and_amend", { name: form.name, reason: correctReason.value });
    confirm.value = null;
    correctReason.value = "";
    queryCache.invalidateQueries({ key: ["white-gift-list"] });
    queryCache.invalidateQueries({ key: ["white-gift", form.name] });
    router.push(`/white-gift/${encodeURIComponent(res.name)}`);
  } catch (e) {
    fail(e);
    confirm.value = null;
  }
}

function onKey(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
    e.preventDefault();
    save();
  }
}
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
useUnsaved(() => dirty.value && !readOnly.value);
onBeforeRouteLeave(() => {
  if (dirty.value && !readOnly.value && !window.confirm("You have unsaved changes. Leave without saving?")) return false;
});

const status = computed(() => (form.docstatus === 1 ? "Submitted" : form.docstatus === 2 ? "Cancelled" : "Draft"));
const title = computed(() => {
  if (isNew.value) return "New White Gift count";
  const d = new Date(form.collection_date + "T00:00:00");
  return `White Gift · ${Number.isNaN(d.getTime()) ? form.collection_date : d.toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" })}`;
});
const tabs = computed(() => [
  { key: "envelopes", label: "Envelopes", total: total.value },
  { key: "items", label: "Other items", count: form.other_items.length },
  { key: "tally", label: "Cash tally", total: tallyTotal.value, ok: tallyBalanced.value && cash.value > 0 },
]);
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <RouterLink to="/white-gift" class="text-xs text-gray-500 hover:text-gray-800">← White Gift</RouterLink>
    <PageHeader :title="title" :subtitle="form.name || 'Not saved yet'">
      <template #actions>
        <StatusBadge :status="status" />
      </template>
    </PageHeader>

    <div v-if="!isNew && loading" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="loadError" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ loadError.message }}</div>

    <template v-else>
      <div v-if="form.docstatus === 2" class="mb-4 p-3 rounded-xl bg-red-50 text-red-800 text-sm">
        This count was cancelled<template v-if="meta.cancel_reason"> — <span v-html="meta.cancel_reason" /></template>.
        <RouterLink v-if="meta.amended_by" :to="`/white-gift/${encodeURIComponent(meta.amended_by)}`" class="font-semibold underline">Open the corrected copy ({{ meta.amended_by }})</RouterLink>
      </div>
      <div v-if="form.amended_from && form.docstatus === 0" class="mb-4 p-3 rounded-xl bg-blue-50 text-blue-800 text-sm">
        Correction of {{ form.amended_from }}. Fix the figures, then submit again.
      </div>

      <!-- Header fields -->
      <div class="bg-white rounded-2xl border border-gray-100 p-4 mb-4 grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div>
          <label class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Collection date</label>
          <input v-model="form.collection_date" type="date" class="cm-field" :disabled="readOnly" />
        </div>
        <div class="sm:col-span-2">
          <label class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Remarks</label>
          <input v-model="form.remarks" type="text" class="cm-field" placeholder="e.g. Christmas Sunday service" :disabled="readOnly" />
        </div>
      </div>

      <!-- Tabs -->
      <div class="flex gap-1 mb-3 overflow-x-auto" role="tablist">
        <button
          v-for="t in tabs" :key="t.key" type="button" role="tab" :aria-selected="activeTab === t.key"
          class="px-3.5 py-2 rounded-xl text-sm font-semibold whitespace-nowrap flex items-center gap-2 border"
          :class="activeTab === t.key ? 'bg-brand-50 text-brand-700 border-brand-100' : 'bg-white text-gray-600 border-gray-100 hover:bg-gray-50'"
          @click="activeTab = t.key"
        >
          {{ t.label }}
          <span v-if="t.count !== undefined" class="text-[11px] text-gray-400">{{ t.count }}</span>
          <CurrencyDisplay v-else :value="t.total" size="xs" />
          <svg v-if="t.ok" class="w-4 h-4 text-green-600" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" /></svg>
        </button>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div class="lg:col-span-2 bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
          <!-- Envelopes -->
          <div v-show="activeTab === 'envelopes'">
            <p class="text-xs text-gray-500 mb-3">
              One line per envelope (or per bundle): pick the birth month written on it — or <b>No month on envelope</b> — and type the amount.
              Amounts accept sums like <code class="bg-gray-100 px-1 rounded">500+1000+200</code>. Tab out of the last amount for a new line.
            </p>
            <div class="hidden sm:flex items-center gap-2 px-1 pb-2 text-[10px] font-semibold text-gray-400 uppercase tracking-wider">
              <span class="w-8">#</span><span class="w-40">Birth month</span><span class="flex-1">Amount</span><span class="w-36">Mode</span><span class="w-8" />
            </div>
            <div class="space-y-2">
              <div
                v-for="(row, idx) in form.white_gift_entry" :key="row._key"
                :ref="(el) => (rowEls[row._key] = el)"
                class="flex flex-wrap sm:flex-nowrap items-center gap-2"
              >
                <span class="w-8 text-xs text-gray-400 tabular">{{ idx + 1 }}</span>
                <select v-model="row.month" class="cm-field cm-select !w-[calc(100%-2.5rem)] sm:!w-40" :disabled="readOnly" :class="row.amount && !row.month ? '!border-amber-400' : ''" aria-label="Birth month">
                  <option value="">Month…</option>
                  <option v-for="m in MONTHS" :key="m" :value="m">{{ m }}</option>
                  <option disabled>──────────</option>
                  <option :value="NO_MONTH">No month on envelope</option>
                </select>
                <div class="flex-1 min-w-[8rem]" @keydown.tab="onAmountTab($event, idx)">
                  <MathInput v-model="row.amount" :disabled="readOnly" />
                </div>
                <div class="inline-flex rounded-xl border border-gray-200 overflow-hidden shrink-0 h-11" role="group" aria-label="Mode">
                  <button
                    v-for="m in ['Cash', 'Cashless']" :key="m" type="button" tabindex="-1" :disabled="readOnly"
                    class="px-3 text-xs font-semibold"
                    :class="row.mode === m ? 'bg-brand-600 text-white' : 'bg-white text-gray-500 hover:bg-gray-50'"
                    @click="row.mode = m"
                  >{{ m }}</button>
                </div>
                <button v-if="!readOnly" type="button" tabindex="-1" class="w-8 h-8 rounded-lg text-gray-300 hover:text-red-600 hover:bg-red-50 shrink-0" aria-label="Remove line" @click="removeEntry(idx)">✕</button>
              </div>
            </div>
            <div v-if="!readOnly" class="mt-3">
              <AppButton size="sm" variant="outline" @click="addEntry(form.white_gift_entry.at(-1)?.month || '')">+ Add line</AppButton>
            </div>
            <p v-if="missingMonth" class="mt-3 text-xs text-amber-700">Some lines have an amount but no month chosen. Pick the birth month, or “No month on envelope”.</p>
          </div>

          <!-- Other items -->
          <div v-show="activeTab === 'items'">
            <p class="text-xs text-gray-500 mb-3">Gifts given as items. They are listed for the record and are not part of the cash total or the books.</p>
            <div v-if="!form.other_items.length" class="text-sm text-gray-400 py-6 text-center">No items.</div>
            <div class="space-y-3">
              <div v-for="(it, idx) in form.other_items" :key="it._key" class="rounded-xl border border-gray-100 p-3 grid grid-cols-2 sm:grid-cols-6 gap-2">
                <div class="col-span-2 sm:col-span-3">
                  <label class="block text-[10px] font-semibold text-gray-400 uppercase mb-1">Item</label>
                  <input v-model="it.item" type="text" class="cm-field" placeholder="e.g. Rice" :disabled="readOnly" />
                </div>
                <div>
                  <label class="block text-[10px] font-semibold text-gray-400 uppercase mb-1">Qty</label>
                  <input v-model.number="it.quantity" type="number" min="0" step="any" class="cm-field text-right tabular" :disabled="readOnly" />
                </div>
                <div class="sm:col-span-2">
                  <label class="block text-[10px] font-semibold text-gray-400 uppercase mb-1">Unit</label>
                  <WgUnitPicker v-model="it.unit" :extra="usedUnits" :disabled="readOnly" />
                </div>
                <div class="sm:col-span-2">
                  <label class="block text-[10px] font-semibold text-gray-400 uppercase mb-1">Est. value</label>
                  <MathInput v-model="it.estimated_value" :disabled="readOnly" />
                </div>
                <div class="sm:col-span-1">
                  <label class="block text-[10px] font-semibold text-gray-400 uppercase mb-1">Month</label>
                  <select v-model="it.month" class="cm-field cm-select" :disabled="readOnly">
                    <option value="">—</option>
                    <option v-for="m in MONTHS" :key="m" :value="m">{{ m.slice(0, 3) }}</option>
                  </select>
                </div>
                <div class="col-span-2 sm:col-span-3 flex items-end gap-2">
                  <div class="flex-1">
                    <label class="block text-[10px] font-semibold text-gray-400 uppercase mb-1">Remarks</label>
                    <input v-model="it.remarks" type="text" class="cm-field" :disabled="readOnly" />
                  </div>
                  <button v-if="!readOnly" type="button" class="w-10 h-11 rounded-lg text-gray-300 hover:text-red-600 hover:bg-red-50" aria-label="Remove item" @click="form.other_items.splice(idx, 1)">✕</button>
                </div>
              </div>
            </div>
            <div v-if="!readOnly" class="mt-3">
              <AppButton size="sm" variant="outline" @click="form.other_items.push(blankItem())">+ Add item</AppButton>
            </div>
          </div>

          <!-- Cash tally -->
          <div v-show="activeTab === 'tally'" class="max-w-xl">
            <p class="text-xs text-gray-500 mb-4">Count the physical cash per denomination. The tally must equal the <b>Cash</b> total before submitting (cashless is not counted here).</p>
            <div class="flex items-center gap-2 px-1 pb-2 text-[10px] font-semibold text-gray-400 uppercase tracking-wider">
              <span class="w-16 shrink-0">Denom.</span><span class="flex-1">Quantity</span><span class="w-28 text-right shrink-0">Total</span>
            </div>
            <div class="space-y-1.5">
              <div v-for="row in form.collection_tally" :key="row.denum_name" class="flex items-center gap-2">
                <span class="w-16 shrink-0 font-bold text-gray-700 tabular text-sm">₱{{ row.denum_name }}</span>
                <div class="flex-1 flex items-center gap-1.5">
                  <input v-model.number="row.quantity" type="number" min="0" inputmode="numeric" placeholder="0" :disabled="readOnly"
                    class="cm-field !h-10 !w-20 text-center tabular" @input="onTallyQty(row)" @focus="$event.target.select()" />
                  <template v-if="String(row.denum_name) === '20'">
                    <span class="text-[10px] text-gray-400 font-medium">bills</span>
                    <input v-model.number="row.quantity_coins" type="number" min="0" inputmode="numeric" placeholder="0" :disabled="readOnly"
                      title="₱20 coins" class="cm-field !h-10 !w-20 text-center tabular" @input="onTallyQty(row)" @focus="$event.target.select()" />
                    <span class="text-[10px] text-gray-400 font-medium">coins</span>
                  </template>
                  <span v-else-if="COIN_DENOMS.has(String(row.denum_name))" class="text-[10px] text-gray-400 font-medium">coins</span>
                </div>
                <div class="w-28 text-right shrink-0"><CurrencyDisplay :value="row.total" /></div>
              </div>
            </div>
            <div class="flex items-baseline justify-end gap-2 mt-4 pt-3 border-t border-gray-100">
              <span class="text-xs font-semibold text-gray-500 uppercase tracking-wider">Tally total</span>
              <CurrencyDisplay :value="tallyTotal" weight="bold" />
            </div>
          </div>
        </div>

        <!-- Summary -->
        <div class="space-y-4">
          <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
            <h2 class="text-sm font-bold text-gray-800 mb-2">Summary</h2>
            <dl class="text-sm space-y-1">
              <div class="flex justify-between"><dt class="text-gray-500">Cash</dt><dd><CurrencyDisplay :value="cash" /></dd></div>
              <div class="flex justify-between"><dt class="text-gray-500">Cashless</dt><dd><CurrencyDisplay :value="cashless" /></dd></div>
              <div class="flex justify-between border-t border-gray-100 pt-1"><dt class="font-semibold">Total</dt><dd><CurrencyDisplay :value="total" weight="bold" /></dd></div>
              <div class="flex justify-between text-xs"><dt class="text-gray-400">Lines</dt><dd class="text-gray-500">{{ entries.length }}</dd></div>
              <div class="flex justify-between text-xs"><dt class="text-gray-400">Items (est., not in total)</dt><dd><CurrencyDisplay :value="itemsValue" size="xs" /></dd></div>
            </dl>
            <div
              class="mt-3 flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-semibold"
              :class="cash === 0 ? 'bg-gray-50 text-gray-400' : tallyBalanced ? 'bg-green-50 text-green-700' : 'bg-amber-50 text-amber-700'"
            >
              <template v-if="cash === 0">No cash to tally.</template>
              <template v-else-if="tallyBalanced">Cash tally matches the cash total.</template>
              <template v-else-if="tallyTotal === 0">Cash tally not counted yet.</template>
              <template v-else>Tally is <CurrencyDisplay :value="Math.abs(tallyDiff)" size="xs" weight="bold" /> {{ tallyDiff > 0 ? "over" : "short of" }} the cash total.</template>
            </div>
            <p v-if="form.journal_entry" class="mt-2 text-[11px] text-gray-400">Posted as {{ form.journal_entry }}</p>
          </div>

          <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
            <h2 class="text-sm font-bold text-gray-800 mb-2">Per birth month</h2>
            <table class="w-full text-sm">
              <tbody>
                <tr v-for="m in perMonth" :key="m.month" :class="m.total ? '' : 'text-gray-300'">
                  <td class="py-0.5" :class="m.month === NO_MONTH ? 'italic' : ''">{{ m.month === NO_MONTH ? "No month" : m.month }}</td>
                  <td class="py-0.5 text-right text-[11px] text-gray-400">{{ m.count || "" }}</td>
                  <td class="py-0.5 text-right"><CurrencyDisplay v-if="m.total" :value="m.total" /><span v-else>—</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div v-if="errorMsg" class="mt-4 p-3 bg-red-50 text-red-700 rounded-xl text-sm">{{ errorMsg }}</div>

      <!-- Action bar -->
      <div class="sticky bottom-0 z-30 mt-5 -mx-4 sm:-mx-6 px-4 sm:px-6 py-3 bg-gray-50/90 backdrop-blur border-t border-gray-200">
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-xs text-gray-500 mr-auto">
            <template v-if="readOnly">{{ form.docstatus === 1 ? "Submitted — posted to the White Gift accounts." : "Cancelled." }}</template>
            <template v-else-if="dirty">Unsaved changes</template>
            <template v-else-if="form.name">Saved</template>
          </span>
          <template v-if="!readOnly">
            <AppButton variant="ghost" size="sm" @click="confirm = 'delete'">{{ form.name ? "Delete" : "Discard" }}</AppButton>
            <AppButton variant="outline" size="sm" :loading="saving" :disabled="!dirty && !!form.name" @click="save">Save draft</AppButton>
            <AppButton size="sm" :loading="submitting" :disabled="!total || !tallyBalanced || missingMonth" :title="!tallyBalanced ? 'The cash tally must match the cash total' : ''" @click="confirm = 'submit'">Submit</AppButton>
          </template>
          <AppButton v-else-if="form.docstatus === 1" variant="outline" size="sm" @click="confirm = 'correct'">Correct…</AppButton>
        </div>
      </div>
    </template>

    <WgModal :open="confirm === 'submit'" title="Submit this count?" @close="confirm = null">
      <p class="text-sm text-gray-600">
        <CurrencyDisplay :value="total" weight="bold" /> will be posted to the White Gift accounts
        (cash <CurrencyDisplay :value="cash" size="xs" />, cashless <CurrencyDisplay :value="cashless" size="xs" />).
        After submitting, changes need a correction.
      </p>
      <template #footer>
        <AppButton variant="outline" class="flex-1" @click="confirm = null">Back</AppButton>
        <AppButton class="flex-1" @click="submit">Submit</AppButton>
      </template>
    </WgModal>

    <WgModal :open="confirm === 'delete'" :title="form.name ? 'Delete this draft?' : 'Discard this count?'" @close="confirm = null">
      <p class="text-sm text-gray-600">Everything entered on this count will be removed.</p>
      <template #footer>
        <AppButton variant="outline" class="flex-1" @click="confirm = null">Keep</AppButton>
        <AppButton variant="danger" class="flex-1" @click="remove">{{ form.name ? "Delete" : "Discard" }}</AppButton>
      </template>
    </WgModal>

    <WgModal :open="confirm === 'correct'" title="Correct this count" subtitle="Cancels it and its journal entry, then opens an editable copy." @close="confirm = null">
      <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Reason *</label>
      <textarea v-model="correctReason" rows="3" class="cm-field !h-auto py-2" placeholder="What needs fixing?" />
      <template #footer>
        <AppButton variant="outline" class="flex-1" @click="confirm = null">Back</AppButton>
        <AppButton class="flex-1" :disabled="!correctReason.trim()" @click="correct">Cancel &amp; correct</AppButton>
      </template>
    </WgModal>
  </div>
</template>
