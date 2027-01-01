<script setup>
import { computed, ref } from "vue";
import { RouterLink } from "vue-router";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import PageHeader from "@/components/PageHeader.vue";
import AppButton from "@/components/AppButton.vue";
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";

const API = "church_management.api.held_money.";
const { data, isPending, error, refetch } = useQuery({ key: ["held-money"], query: () => call(API + "get") });

const NAMES = { Cash: "Cash on hand", GCash: "GCash" };
const day = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-PH", { month: "short", day: "numeric", year: "numeric" });
const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);

// ---------- a new movement
const form = ref(null);
const busy = ref(false);
const message = ref("");
function open(channel) {
  message.value = "";
  form.value = { channel, direction: "Out", posting_date: today, amount: null, description: "", received_by: "", reference: "" };
}
const heldNow = computed(() => data.value?.boxes.find((b) => b.channel === form.value?.channel)?.held || 0);
const ready = computed(() => form.value && Number(form.value.amount) > 0 && form.value.description.trim().length >= 5);
async function record() {
  busy.value = true;
  message.value = "";
  try {
    await call(API + "add_entry", { ...form.value, amount: Number(form.value.amount), received_by: form.value.direction === "Out" ? form.value.received_by : "" });
    form.value = null;
    refetch();
  } catch (e) {
    message.value = e.messages?.[0] || e.message;
  } finally {
    busy.value = false;
  }
}

// ---------- undo one (kept in the audit log)
async function cancel(m) {
  const reason = prompt(`Why is "${m.what}" being cancelled? (It stays in the Audit Log.)`);
  if (!reason) return;
  try {
    await call(API + "cancel_entry", { name: m.document, reason });
    refetch();
  } catch (e) {
    alert(e.messages?.[0] || e.message);
  }
}
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <PageHeader title="Cash on Hand" subtitle="The money we counted, and the part held aside in case the school asks to be paid." />

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }} <button class="underline" @click="refetch()">Try again</button></div>
    <div v-else-if="!data.boxes.length" class="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
      Tracking starts from the counted cash on the <RouterLink to="/year-opening" class="font-semibold underline">Year Opening</RouterLink> page. Confirm the year's balances there first.
    </div>

    <template v-else>
      <div class="mb-4 rounded-2xl border border-gray-100 bg-white p-4 text-sm text-gray-700">
        Recorded as owed to creditors: <CurrencyDisplay :value="data.owed" weight="bold" />.
        When the school shows a bill it paid, record it under <RouterLink to="/creditors" class="font-semibold text-brand-700 underline">Creditors</RouterLink> with the bill's date, then press Reimburse. Bills from before {{ data.boxes[0].year }} are paid from the money held aside, so no fund loses money.
      </div>

      <section v-for="b in data.boxes" :key="b.channel" class="mb-5 rounded-2xl border border-gray-100 bg-white p-4">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h2 class="text-base font-bold text-gray-900">{{ NAMES[b.channel] }}</h2>
          <AppButton size="sm" variant="secondary" @click="open(b.channel)">Add or use money</AppButton>
        </div>
        <dl class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div class="rounded-xl bg-gray-50 p-3">
            <dt class="text-xs font-semibold text-gray-500">Should be there now</dt>
            <dd><CurrencyDisplay :value="b.expected" size="lg" /></dd>
            <dd class="text-xs text-gray-500">Counted for January 1: <CurrencyDisplay :value="b.counted" size="xs" /></dd>
          </div>
          <div class="rounded-xl bg-gray-50 p-3">
            <dt class="text-xs font-semibold text-gray-500">For disbursements</dt>
            <dd><CurrencyDisplay :value="b.expected - b.held" size="lg" /></dd>
            <dd class="text-xs text-gray-500">Declared for January 1: <CurrencyDisplay :value="b.declared_at_start" size="xs" /></dd>
          </div>
          <div class="rounded-xl bg-amber-50 p-3">
            <dt class="text-xs font-semibold text-amber-800">Held aside</dt>
            <dd><CurrencyDisplay :value="b.held" size="lg" /></dd>
            <dd class="text-xs text-amber-800">On January 1: <CurrencyDisplay :value="b.held_at_start" size="xs" /></dd>
          </div>
        </dl>
        <p class="mt-2 text-xs text-gray-500">
          {{ b.channel === "Cash" ? "General fund cash only. Mission, Benevolence and White Gift cash is kept separately." : "The cashless money of every fund." }}
          If a new count differs from "Should be there now", a collection or claim is missing, or money moved without being recorded.
        </p>

        <h3 class="mt-4 mb-1 text-sm font-bold text-gray-900">Movements of the money held aside</h3>
        <p v-if="!b.moves.length" class="text-sm text-gray-500">None yet.</p>
        <ul v-else class="divide-y divide-gray-100">
          <li v-for="m in b.moves" :key="m.kind + m.document + m.what" class="py-2 flex items-start gap-3 text-sm">
            <div class="flex-1 min-w-0">
              <p class="text-gray-900">{{ m.what }}</p>
              <p class="text-xs text-gray-500">
                {{ day(m.date) }}<template v-if="m.who"> · received by {{ m.who }}</template><template v-if="m.reference"> · {{ m.reference }}</template>
                <button v-if="m.kind === 'entry'" class="ml-2 font-semibold text-red-700 underline cursor-pointer" @click="cancel(m)">Cancel</button>
              </p>
            </div>
            <div class="text-right shrink-0 tabular-nums">
              <p class="font-semibold text-gray-900">{{ m.amount < 0 ? "−" : "+" }}<CurrencyDisplay :value="Math.abs(m.amount)" /></p>
              <p class="text-xs text-gray-500">left <CurrencyDisplay :value="m.balance" size="xs" /></p>
            </div>
          </li>
        </ul>

        <details v-if="b.months.length" class="mt-4 text-sm">
          <summary class="cursor-pointer font-semibold text-gray-700">Month by month</summary>
          <div class="overflow-x-auto">
            <table class="mt-2 w-full text-xs tabular-nums">
              <thead>
                <tr class="text-gray-500 border-b border-gray-100">
                  <th class="py-2 pr-2 text-left font-semibold">Month</th><th class="py-2 px-2 text-right font-semibold">Collected</th>
                  <th class="py-2 px-2 text-right font-semibold">Paid out</th><th class="py-2 px-2 text-right font-semibold">Held aside moved</th>
                  <th class="py-2 pl-2 text-right font-semibold">Should be there</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-gray-50">
                <tr v-for="m in b.months" :key="m.label">
                  <td class="py-1.5 pr-2 whitespace-nowrap">{{ m.label }}</td>
                  <td class="py-1.5 px-2 text-right"><CurrencyDisplay :value="m.collected" size="xs" /></td>
                  <td class="py-1.5 px-2 text-right"><CurrencyDisplay :value="m.paid" size="xs" /></td>
                  <td class="py-1.5 px-2 text-right"><CurrencyDisplay :value="m.held" size="xs" /></td>
                  <td class="py-1.5 pl-2 text-right"><CurrencyDisplay :value="m.expected" size="xs" weight="bold" /></td>
                </tr>
              </tbody>
            </table>
          </div>
        </details>
      </section>
    </template>

    <Teleport to="body">
      <div v-if="form" class="fixed inset-0 z-[70] flex items-end sm:items-center justify-center sm:p-4">
        <div class="absolute inset-0 bg-black/40" @click="form = null" />
        <form class="relative bg-white rounded-t-2xl sm:rounded-2xl shadow-xl w-full sm:max-w-md p-5 space-y-3 max-h-[90vh] overflow-y-auto" role="dialog" aria-modal="true" aria-labelledby="held-title" @submit.prevent="record">
          <h3 id="held-title" class="text-base font-bold">{{ NAMES[form.channel] }}: money held aside</h3>
          <p class="text-xs text-gray-500">{{ form.direction === "Out" ? "We spent or gave away some of this money, so it goes down. To pay a bill from the school, use Creditors instead." : "We found or received extra money that belongs to no fund, so it goes up." }}</p>
          <div class="grid grid-cols-2 gap-1 p-1 rounded-xl bg-gray-100 text-sm font-medium" role="group" aria-label="Was money used or added?">
            <button v-for="d in [{ k: 'Out', l: 'Money used' }, { k: 'In', l: 'Money added' }]" :key="d.k" type="button" class="py-2 rounded-lg cursor-pointer"
                    :class="form.direction === d.k ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-600'" :aria-pressed="form.direction === d.k" @click="form.direction = d.k">{{ d.l }}</button>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <label class="block text-xs font-semibold text-gray-600">Date<input v-model="form.posting_date" type="date" :max="today" class="cm-field mt-1" required /></label>
            <label class="block text-xs font-semibold text-gray-600">Amount<input v-model="form.amount" type="number" min="0.01" step="0.01" inputmode="decimal" class="cm-field mt-1 text-right" required /></label>
          </div>
          <label class="block text-xs font-semibold text-gray-600">{{ form.direction === "Out" ? "What was it used for?" : "Where did it come from?" }}<input v-model="form.description" class="cm-field mt-1" required /></label>
          <div class="grid grid-cols-2 gap-3">
            <label v-if="form.direction === 'Out'" class="block text-xs font-semibold text-gray-600">Who received it?<input v-model="form.received_by" class="cm-field mt-1" /></label>
            <label class="block text-xs font-semibold text-gray-600">Receipt no.<input v-model="form.reference" class="cm-field mt-1" /></label>
          </div>
          <p class="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">
            Held aside: <CurrencyDisplay :value="heldNow" /><template v-if="Number(form.amount) > 0"> → <CurrencyDisplay :value="heldNow + (form.direction === 'Out' ? -1 : 1) * Number(form.amount)" weight="bold" /></template>
          </p>
          <p v-if="message" class="text-sm text-red-700" role="alert">{{ message }}</p>
          <div class="flex gap-2 pt-1">
            <AppButton type="button" variant="secondary" class="flex-1" @click="form = null">Close</AppButton>
            <AppButton type="submit" class="flex-1" :loading="busy" :disabled="!ready">Record</AppButton>
          </div>
        </form>
      </div>
    </Teleport>
  </div>
</template>
