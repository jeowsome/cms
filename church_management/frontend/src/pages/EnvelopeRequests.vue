<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import AppButton from "@/components/AppButton.vue";
import PageHeader from "@/components/PageHeader.vue";

/**
 * Requests from the public "Find your envelope number" page (/envelope):
 * people who couldn't find their name. Administrators give a number and set
 * the status; a Done request is then found by name on the public page.
 */
const API = "church_management.api.envelope.";
const STATUSES = ["New", "Checking", "Done", "Declined"];
const STATUS_CLASS = {
  New: "bg-amber-100 text-amber-900",
  Checking: "bg-sky-100 text-sky-800",
  Done: "bg-emerald-100 text-emerald-800",
  Declined: "bg-gray-200 text-gray-700",
};

const { data, isPending, error, refetch } = useQuery({ key: ["envelope-requests"], query: () => call(API + "get_requests") });
const show = ref("Open");
const count = (s) => rowsFor(s).length;
function rowsFor(s) {
  const rows = data.value?.rows || [];
  return s === "All" ? rows : rows.filter((r) => (s === "Open" ? ["New", "Checking"].includes(r.status) : r.status === s));
}
const rows = computed(() => rowsFor(show.value));

// One draft per request, kept while the list reloads.
const drafts = reactive({});
const saving = reactive({});
const message = reactive({});
watch(() => data.value?.rows, (list) => {
  for (const r of list || []) drafts[r.name] = { status: r.status, number_given: r.number_given || "", admin_note: r.admin_note || "" };
}, { immediate: true });
const changed = (r) => {
  const d = drafts[r.name];
  return d && (d.status !== r.status || String(d.number_given || "") !== String(r.number_given || "") || d.admin_note !== (r.admin_note || ""));
};
/** Who already has the number typed, when it's someone else. */
function takenBy(r) {
  const who = data.value?.taken?.[drafts[r.name]?.number_given];
  return who && who.toLowerCase() !== `${r.first_name} ${r.last_name}`.toLowerCase() ? who : "";
}
function give(r, number) {
  Object.assign(drafts[r.name], { number_given: number, status: "Done" });
}
async function save(r) {
  message[r.name] = "";
  saving[r.name] = true;
  try {
    await call(API + "update_request", { name: r.name, ...drafts[r.name], number_given: drafts[r.name].number_given || 0 });
    await refetch();
  } catch (e) {
    message[r.name] = e.message || "Could not save.";
  } finally {
    saving[r.name] = false;
  }
}

const day = (v, o) => new Date(String(v).slice(0, 19).replace(" ", "T")).toLocaleString("en-PH", o);
const fmtDate = (v) => day(v.length === 10 ? v + " 00:00:00" : v, { month: "short", day: "numeric", year: "numeric" });
const fmtWhen = (v) => day(v, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <PageHeader title="Envelope requests" subtitle="From people who couldn't find their name on the envelope page. Once a request is Done, they see their number when they search their name.">
      <template #actions><a href="/envelope" target="_blank" rel="noopener" class="text-sm font-semibold text-brand-700 hover:underline">Open the public page</a></template>
    </PageHeader>

    <div class="flex flex-wrap gap-2 mb-4" role="group" aria-label="Show requests">
      <button v-for="s in ['Open', 'Done', 'Declined', 'All']" :key="s" type="button" :aria-pressed="show === s" class="px-3 min-h-[2.5rem] rounded-xl text-sm font-semibold border transition-colors" :class="show === s ? 'bg-brand-600 border-brand-600 text-white' : 'bg-white border-gray-200 text-gray-700 hover:bg-gray-50'" @click="show = s">{{ s }} ({{ count(s) }})</button>
    </div>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>
    <div v-else-if="!rows.length" class="p-8 text-center bg-white rounded-2xl border border-gray-200 text-sm text-gray-600">{{ show === "Open" ? "No requests waiting." : "No requests here." }}</div>
    <ul v-else class="bg-white rounded-2xl border border-gray-200 divide-y divide-gray-200">
      <li v-for="r in rows" :key="r.name" class="p-4 grid gap-4 md:grid-cols-2">
        <div class="min-w-0">
          <p class="text-base font-bold text-gray-900 break-words">{{ r.first_name }} {{ r.last_name }}
            <span class="ml-1 inline-block px-1.5 rounded-md text-[11px] font-bold leading-5 align-middle" :class="STATUS_CLASS[r.status]">{{ r.status }}</span></p>
          <dl class="mt-2 grid grid-cols-[8.5rem_1fr] gap-y-1 text-sm text-gray-900">
            <dt class="text-gray-600">Gender</dt><dd>{{ r.gender }}</dd>
            <dt class="text-gray-600">Birthday</dt><dd>{{ fmtDate(r.birthday) }}</dd>
            <dt class="text-gray-600">Member since</dt><dd class="break-words">{{ r.member_since || "Not given" }}</dd>
            <dt class="text-gray-600">Last envelope no.</dt><dd>{{ r.last_envelope_number || "Not given" }}</dd>
            <dt class="text-gray-600">Sent</dt><dd>{{ fmtWhen(r.submitted_on) }}</dd>
            <template v-if="r.handled_by"><dt class="text-gray-600">Updated</dt><dd>{{ r.handled_by }}, {{ fmtWhen(r.handled_on) }}</dd></template>
          </dl>
          <div v-if="r.matches.length" class="mt-3 text-sm">
            <p class="font-semibold text-gray-700">May already be on the list</p>
            <p v-for="m in r.matches" :key="m.number" class="mt-1 text-gray-900">No. {{ m.number }}, {{ m.name }}<span v-if="m.old_number" class="text-gray-600"> (old no. {{ m.old_number }})</span>
              <button type="button" class="ml-1 font-semibold text-brand-700 hover:underline" @click="give(r, m.number)">Use {{ m.number }}</button></p>
          </div>
        </div>

        <form v-if="drafts[r.name]" class="grid grid-cols-2 gap-3 content-start" @submit.prevent="save(r)">
          <label class="block"><span class="text-xs font-semibold text-gray-600">Status</span>
            <select v-model="drafts[r.name].status" class="cm-field cm-select mt-1"><option v-for="s in STATUSES" :key="s">{{ s }}</option></select></label>
          <label class="block"><span class="text-xs font-semibold text-gray-600">Number given</span>
            <input v-model="drafts[r.name].number_given" type="number" min="1" inputmode="numeric" class="cm-field tabular mt-1" /></label>
          <p class="col-span-2 -mt-1 text-xs" :class="takenBy(r) ? 'text-amber-800 font-semibold' : 'text-gray-600'">
            <template v-if="takenBy(r)">No. {{ drafts[r.name].number_given }} belongs to {{ takenBy(r) }}. Use it only if this is the same person.</template>
            <template v-else>Next free number: <button type="button" class="font-semibold text-brand-700 hover:underline" @click="give(r, data.next_number)">{{ data.next_number }}</button></template>
          </p>
          <label class="block col-span-2"><span class="text-xs font-semibold text-gray-600">Note (only administrators see this)</span>
            <input v-model="drafts[r.name].admin_note" type="text" class="cm-field mt-1" /></label>
          <p v-if="message[r.name]" role="alert" class="col-span-2 p-2.5 rounded-xl bg-red-50 text-red-700 text-sm">{{ message[r.name] }}</p>
          <div class="col-span-2"><AppButton type="submit" size="sm" :loading="!!saving[r.name]" :disabled="!changed(r)">Save</AppButton></div>
        </form>
      </li>
    </ul>
  </div>
</template>
