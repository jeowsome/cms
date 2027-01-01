<script setup>
import { computed, ref, watch } from "vue";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import PageHeader from "@/components/PageHeader.vue";
import AppButton from "@/components/AppButton.vue";
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";
import YearSwitcher from "@/components/YearSwitcher.vue";

const today = new Date();
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const thisYear = today.getFullYear();
const FIRST_YEAR = 2026; // disbursements are complete from here on
const years = Array.from({ length: Math.max(1, thisYear - FIRST_YEAR + 1) }, (_, i) => FIRST_YEAR + i);
// A whole year, or up to the end of this month while the year is running
const yearRange = (y) => ({ from: `${y}-01-01`, to: y === thisYear ? iso(new Date(y, today.getMonth() + 1, 0)) : `${y}-12-31` });

const applied = ref(yearRange(thisYear));
const fromDate = ref(applied.value.from);
const toDate = ref(applied.value.to);
// Picking a year sets From and To; they can still be narrowed by hand
const year = computed({
  get: () => Number(applied.value.from.slice(0, 4)),
  set: (y) => {
    applied.value = yearRange(y);
    fromDate.value = applied.value.from;
    toDate.value = applied.value.to;
  },
});

const { data: fs, isPending, error, refetch } = useQuery({
  key: () => ["fund-summary", applied.value.from, applied.value.to],
  query: () => call("church_management.api.finance.get_fund_summary", { from_date: applied.value.from, to_date: applied.value.to }),
});

function apply() {
  applied.value = { from: fromDate.value, to: toDate.value };
}

const ORDER = ["Mission", "Benevolence", "White Gift", "General"];
const fundRows = computed(() => (fs.value?.funds || []).slice().sort((a, b) => ORDER.indexOf(a.fund) - ORDER.indexOf(b.fund)));

const longDate = (s) => new Date(`${s}T00:00:00`).toLocaleDateString("en-PH", { month: "long", day: "numeric", year: "numeric" });
// Last year's White Gift pays for this year's projects, so its balance has two parts
const wgBeginning = computed(() => fs.value?.beginning?.white_gift || null);
const wgYear = computed(() => wgBeginning.value && fs.value.from_date.slice(0, 4) === fs.value.to_date.slice(0, 4) ? wgBeginning.value.year + 1 : null);

// Cash, cashless and their total. Rows follow the fund from start to balance;
// the lower ones say where that balance sits.
const CHANNELS = ["cash", "cashless"];
const split = computed(() => !!fs.value?.by_channel); // the server's older answer has totals only
const trio = (f, key) => [...(split.value ? CHANNELS : []).map((c) => f.by_channel[c][key]), f[key]];
const wgTrio = (key) => [...(split.value ? CHANNELS : []).map((c) => wgBeginning.value.by_channel[c][key]), wgBeginning.value[key]];
const any = (vals) => vals.some((v) => Math.abs(v) >= 0.005);
function fundTable(f) {
  const wg = f.fund === "White Gift";
  const rows = [{ label: "Beginning balance", values: trio(f, "beginning") }];
  if (wg && wgBeginning.value && any(trio(f, "beginning"))) {
    rows.push({ label: `Collected in ${wgBeginning.value.year}`, values: wgTrio("collected"), sub: true });
    rows.push({ label: "Left from earlier years", values: wgTrio("left_from_earlier"), sub: true });
  }
  rows.push({ label: "Collections", values: trio(f, "collections") }, { label: "Disbursements", values: trio(f, "disbursements") });
  if (any(trio(f, "adjustment"))) rows.push({ label: "Declared in the Year Opening", values: trio(f, "adjustment") });
  rows.push({ label: "Balance", values: trio(f, "balance"), strong: true });
  if (wg && wgYear.value && f.collections) {
    const spent = trio(f, "disbursements");
    rows.push({ label: "Left of the beginning balance", values: trio(f, "beginning").map((v, i) => v - spent[i]), sub: true });
    rows.push({ label: `Collected in ${wgYear.value}, for ${wgYear.value + 1}`, values: trio(f, "collections"), sub: true });
  }
  rows.push({ label: "Paid out (church money)", values: trio(f, "paid_out"), sub: true, line: true }, { label: "Pending claims", values: trio(f, "pending"), sub: true });
  if (any(trio(f, "pending_before"))) rows.push({ label: `Pending from before ${longDate(fs.value.from_date)}`, values: trio(f, "pending_before"), sub: true });
  rows.push({ label: "Owed to creditors", values: trio(f, "owed"), sub: true });
  return rows;
}
// One side below zero while the fund is fine: money changed hands between the two
const crossed = (f) => split.value && CHANNELS.find((c) => f.by_channel[c].balance < -0.005);
const plain = new Intl.NumberFormat("en-PH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const amount = (v) => plain.format(Math.abs(v) < 0.005 ? 0 : v).replace("-", "−");

// Comments per fund, saved with the period
const comments = ref({});
const saving = ref({});
const savedAt = ref({});
watch(fs, (v) => {
  if (!v) return;
  const c = {};
  for (const f of ORDER) c[f] = v.comments?.[f]?.comments || "";
  comments.value = c;
  savedAt.value = {};
});
async function saveComment(fund) {
  saving.value = { ...saving.value, [fund]: true };
  try {
    await call("church_management.api.finance.save_fund_comment", {
      from_date: fs.value.from_date, to_date: fs.value.to_date, fund, comments: comments.value[fund],
    });
    savedAt.value = { ...savedAt.value, [fund]: new Date().toLocaleTimeString() };
  } catch (e) {
    alert(e.messages?.[0] || e.message);
  } finally {
    saving.value = { ...saving.value, [fund]: false };
  }
}
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <PageHeader title="Fund Summary" :subtitle="fs ? `${fs.period} · ${fs.months} month${fs.months === 1 ? '' : 's'}` : ''">
      <template #actions><YearSwitcher v-model="year" :years="years" /></template>
    </PageHeader>

    <div class="flex flex-wrap items-end gap-3 mb-5 bg-white rounded-2xl border border-gray-100 p-4">
      <div>
        <label class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">From</label>
        <input v-model="fromDate" type="date" class="cm-field" />
      </div>
      <div>
        <label class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">To</label>
        <input v-model="toDate" type="date" class="cm-field" />
      </div>
      <AppButton @click="apply">Show</AppButton>
      <p class="text-xs text-gray-500 basis-full">
        Beginning balance = what was left of everything before the From date. Collections = posted collections. Disbursements = claimed + unclaimed lines of the months in range, by the account they are charged to; voided lines are left out.
      </p>
    </div>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>

    <template v-else-if="fs">
      <!-- Totals -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-5" :class="fs.beginning ? 'lg:grid-cols-4' : 'lg:grid-cols-3'">
        <div v-if="fs.beginning" class="bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] text-sky-700 uppercase tracking-wide font-semibold">Beginning balance</p>
          <CurrencyDisplay :value="fs.beginning.total" size="lg" />
          <p v-if="fs.by_channel" class="text-xs text-gray-600 tabular-nums"><span class="whitespace-nowrap">Cash {{ amount(fs.by_channel.cash.beginning) }}</span> · <span class="whitespace-nowrap">Cashless {{ amount(fs.by_channel.cashless.beginning) }}</span></p>
          <dl class="mt-2 space-y-1 text-sm">
            <div v-for="f in ORDER" :key="f" class="flex justify-between"><dt class="text-gray-500">{{ f }}</dt><dd><CurrencyDisplay :value="fs.beginning.by_fund[f]" /></dd></div>
          </dl>
          <p class="mt-2 text-xs text-gray-500">
            As of {{ longDate(fs.from_date) }}<template v-if="fs.beginning.opening_year">, from the {{ fs.beginning.opening_year }} opening</template>
            <RouterLink to="/year-opening" class="text-brand-700 hover:underline ml-1">Year Opening</RouterLink>
          </p>
        </div>
        <div class="bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] text-emerald-600 uppercase tracking-wide font-semibold">Total collections</p>
          <CurrencyDisplay :value="fs.collections.total" size="lg" />
          <p v-if="fs.by_channel" class="text-xs text-gray-600 tabular-nums"><span class="whitespace-nowrap">Cash {{ amount(fs.by_channel.cash.collections) }}</span> · <span class="whitespace-nowrap">Cashless {{ amount(fs.by_channel.cashless.collections) }}</span></p>
          <dl class="mt-2 space-y-1 text-sm">
            <div v-for="f in ORDER" :key="f" class="flex justify-between"><dt class="text-gray-500">{{ f }}</dt><dd><CurrencyDisplay :value="fs.collections.by_fund[f]" /></dd></div>
          </dl>
        </div>
        <div class="bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] text-rose-600 uppercase tracking-wide font-semibold">Total disbursements</p>
          <CurrencyDisplay :value="fs.disbursements.total" size="lg" />
          <p v-if="fs.by_channel" class="text-xs text-gray-600 tabular-nums"><span class="whitespace-nowrap">Cash {{ amount(fs.by_channel.cash.disbursements) }}</span> · <span class="whitespace-nowrap">Cashless {{ amount(fs.by_channel.cashless.disbursements) }}</span></p>
          <dl class="mt-2 space-y-1 text-sm">
            <div v-for="f in ORDER" :key="f" class="flex justify-between"><dt class="text-gray-500">{{ f }}</dt><dd><CurrencyDisplay :value="fs.disbursements.by_fund[f]" /></dd></div>
          </dl>
        </div>
        <div v-if="fs.balance" class="bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] uppercase tracking-wide font-semibold" :class="fs.balance.total >= 0 ? 'text-emerald-600' : 'text-rose-600'">Left to spend</p>
          <CurrencyDisplay :value="fs.balance.total" size="lg" colored />
          <p v-if="fs.by_channel" class="text-xs text-gray-600 tabular-nums"><span class="whitespace-nowrap">Cash {{ amount(fs.by_channel.cash.balance) }}</span> · <span class="whitespace-nowrap">Cashless {{ amount(fs.by_channel.cashless.balance) }}</span></p>
          <dl class="mt-2 space-y-1 text-sm">
            <div v-for="f in ORDER" :key="f" class="flex justify-between"><dt class="text-gray-500">{{ f }}</dt><dd><CurrencyDisplay :value="fs.balance.by_fund[f]" colored /></dd></div>
          </dl>
          <p class="mt-2 text-xs text-gray-500">{{ fs.surplus >= 0 ? "Surplus" : "Deficit" }} of this period: <CurrencyDisplay :value="fs.surplus" size="xs" colored /></p>
        </div>
        <div v-else class="bg-white rounded-2xl border border-gray-100 p-4">
          <p class="text-[11px] uppercase tracking-wide font-semibold" :class="fs.surplus >= 0 ? 'text-emerald-600' : 'text-rose-600'">{{ fs.surplus >= 0 ? "Surplus" : "Deficit" }}</p>
          <CurrencyDisplay :value="fs.surplus" size="lg" colored />
          <p class="mt-2 text-xs text-gray-500">Total collections − total disbursements.</p>
        </div>
      </div>

      <!-- Per fund -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-5">
        <div v-for="f in fundRows" :key="f.fund" class="bg-white rounded-2xl border border-gray-100 p-4">
          <table class="w-full text-xs sm:text-[13px] tabular-nums">
            <thead>
              <tr class="text-gray-500">
                <th scope="col" class="pb-1 text-left text-sm font-bold text-gray-900">{{ f.fund }} Fund</th>
                <template v-if="split"><th scope="col" class="pb-1 pl-2 text-right font-semibold">Cash</th><th scope="col" class="pb-1 pl-2 text-right font-semibold">Cashless</th></template><th scope="col" class="pb-1 pl-2 text-right font-semibold">Total</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in fundTable(f)" :key="r.label" :class="[r.strong ? 'border-y border-gray-200 font-bold text-gray-900' : r.sub ? 'text-gray-500' : 'text-gray-800', r.line ? 'border-t border-gray-100' : '']">
                <th scope="row" class="py-1 text-left" :class="[r.strong ? 'font-bold' : 'font-normal']">{{ r.label }}</th>
                <td v-for="(v, i) in r.values" :key="i" class="py-1 pl-2 text-right whitespace-nowrap" :class="[i === r.values.length - 1 && !r.sub ? 'font-semibold' : '', r.strong && v < -0.005 ? 'text-red-600' : '']">{{ amount(v) }}</td>
              </tr>
            </tbody>
          </table>
          <p v-if="f.collections || f.disbursements" class="mt-1 text-xs text-gray-500">Per month: {{ amount(f.avg_collections) }} collected, {{ amount(f.avg_disbursements) }} disbursed.</p>
          <p v-if="crossed(f)" class="mt-2 rounded-lg bg-amber-50 px-2.5 py-2 text-xs text-amber-900">
            More {{ crossed(f) }} was given out than came in as {{ crossed(f) }}, so part was probably paid with {{ crossed(f) === "cash" ? "cashless" : "cash" }} money. Go by the total.
          </p>
          <div class="mt-3">
            <label class="block text-[11px] font-semibold text-gray-500 uppercase tracking-wide mb-1">Comments for {{ f.fund }}</label>
            <textarea v-model="comments[f.fund]" rows="3" class="cm-field resize-y text-sm" placeholder="Notes for this period…" />
            <div class="flex items-center justify-end gap-2 mt-1">
              <span v-if="savedAt[f.fund]" class="text-[11px] text-emerald-600">Saved {{ savedAt[f.fund] }}</span>
              <AppButton size="sm" variant="outline" :loading="saving[f.fund]" @click="saveComment(f.fund)">Save comments</AppButton>
            </div>
          </div>
        </div>
      </div>

      <!-- General by purpose, by purpose, by department -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div class="bg-white rounded-2xl border border-gray-100 p-4">
          <h3 class="text-sm font-bold text-gray-900 mb-2">Disbursement per purpose</h3>
          <div v-for="(v, p) in fs.by_purpose" :key="p" class="flex justify-between text-sm py-0.5">
            <span class="text-gray-600">{{ p }}</span><CurrencyDisplay :value="v" />
          </div>
          <h4 class="text-xs font-bold text-gray-500 uppercase tracking-wide mt-4 mb-1">General fund by purpose</h4>
          <div v-for="(v, p) in fs.disbursements.general_by_purpose" :key="'g' + p" class="flex justify-between text-sm py-0.5">
            <span class="text-gray-600">{{ p }}</span><CurrencyDisplay :value="v" />
          </div>
        </div>
        <div class="bg-white rounded-2xl border border-gray-100 p-4">
          <h3 class="text-sm font-bold text-gray-900 mb-2">Disbursement per department</h3>
          <div v-for="d in fs.by_department" :key="d.department" class="mb-2">
            <div class="flex justify-between text-sm font-semibold"><span>{{ d.department }}</span><CurrencyDisplay :value="d.total" weight="bold" /></div>
            <div v-for="(v, p) in d.purposes" :key="p" class="flex justify-between text-xs text-gray-500 pl-3"><span>{{ p }}</span><CurrencyDisplay :value="v" size="xs" /></div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
