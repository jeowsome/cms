<script setup>
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { call } from "@/composables/useFrappeApi";
import MathInput from "@/components/MathInput.vue";
import AppButton from "@/components/AppButton.vue";
import SearchSelect from "@/components/SearchSelect.vue";
import { useSessionStore } from "@/stores/session";
import { RELATIONS, REPLACES, STATUSES, addDays, dateRuns, fmtDate, fmtRange, fmtRun } from "@/utils/calendar";
// The editor (Tiptap) is large; load it only when a form opens.
const MarkdownEditor = defineAsyncComponent(() => import("@/components/MarkdownEditor.vue"));

/**
 * Add or edit one church calendar activity (Administrator), or read it
 * (everyone else). Conflicts are checked on the server as the form changes,
 * so a clash shows before saving. An activity may have no date yet: it is
 * then planned for a GPOA year. Several picked days (`defaults.dates`) make
 * one event per run of days, or one on each day.
 */
const props = defineProps({
  isOpen: { type: Boolean, default: false },
  activity: { type: Object, default: null }, // existing activity, or null for new
  defaults: { type: Object, default: () => ({}) }, // e.g. { start_date, department, year, dates, no_date, set_date }
  options: { type: Object, default: () => ({}) }, // get_planner_options()
});
const emit = defineEmits(["close", "saved", "partial", "deleted"]);

const API = "church_management.api.church_calendar.";
const session = useSessionStore();
const form = ref({});
const days = ref(1);
const noDate = ref(false);
const dates = ref([]); // several days picked on the calendar, for a new event
const eachDay = ref(false);
const planYear = ref(null); // the GPOA year of an activity without a date
const conflicts = ref([]);
const checking = ref(false);
const saving = ref(false);
const errorMsg = ref("");
const newVenue = ref(null);

const departments = computed(() => props.options.departments || []);
const readOnly = computed(() => !!props.activity && !props.activity.can_edit);
const yearOptions = computed(() => {
  const s = new Set(props.options.gpoa_years || []);
  if (planYear.value) s.add(planYear.value);
  return [...s].sort((a, b) => a - b);
});
const departmentOptions = computed(() => {
  const list = [...departments.value];
  if (form.value?.department && !list.includes(form.value.department)) list.push(form.value.department);
  return list.map((d) => ({ value: d, label: d }));
});
const statusOptions = computed(() =>
  STATUSES.filter((s) => !noDate.value || s !== "Done") // a date is needed before it is done
);

watch(
  () => props.isOpen,
  (open) => {
    if (!open) return;
    errorMsg.value = "";
    conflicts.value = [];
    newVenue.value = null;
    const a = props.activity;
    form.value = a
      ? { ...a }
      : {
          title: "",
          department: props.defaults.department || (departments.value.length === 1 ? departments.value[0] : ""),
          status: "Proposed",
          start_date: props.defaults.start_date || "",
          end_date: props.defaults.start_date || "",
          all_day: 0,
          start_time: "",
          end_time: "",
          venue: props.defaults.no_date ? "" : "Church",
          location_details: "",
          service_relation: "Separate from worship service",
          budget: null,
          sponsored: 0,
          sponsored_by: "",
          pledged_amount: null,
          transport_needed: 0,
          headcount: null,
          notes: "",
          details: "",
          is_public: 1,
          gpoa: props.defaults.gpoa || null,
        };
    form.value.all_day = form.value.all_day ? 1 : 0;
    form.value.sponsored = form.value.sponsored ? 1 : 0;
    form.value.details ||= "";
    days.value = spanDays(form.value.start_date, form.value.end_date);
    noDate.value = a ? !a.start_date && !props.defaults.set_date : !!props.defaults.no_date;
    dates.value = !a && props.defaults.dates?.length > 1 ? [...props.defaults.dates] : [];
    eachDay.value = false;
    planYear.value = yearOf(form.value) || props.defaults.year || new Date().getFullYear();
    check();
  }
);

// ---------- several picked days
const severalDays = computed(() => !props.activity && !noDate.value && dates.value.length > 1);
const runs = computed(() => dateRuns(dates.value));
/** The events that will be made: [{ start, end, days }]. */
const occasions = computed(() =>
  eachDay.value ? dates.value.map((d) => ({ start: d, end: d, days: 1 })) : runs.value);
const runsText = computed(() =>
  runs.value.length === 1 ? `One event, ${fmtRun(runs.value[0])}` : `${runs.value.length} events: ${runs.value.map(fmtRun).join(", ")}`);
function chooseOneDate() {
  form.value.start_date = dates.value[0];
  days.value = 1;
  dates.value = [];
}
const onDays = (o) => ({ ...form.value, start_date: o.start, end_date: o.end });

function yearOf(a) {
  return Number(String(a.start_date || "").slice(0, 4)) || Number(String(a.gpoa || "").match(/\d{4}$/)?.[0]) || null;
}
/** What is sent: without a date, the year instead of dates and times. */
function payload() {
  if (!noDate.value) return form.value;
  return { ...form.value, start_date: "", end_date: "", start_time: "", end_time: "", all_day: 0, year: planYear.value };
}
function spanDays(s, e) {
  if (!s || !e) return 1;
  return Math.max(1, Math.round((new Date(e) - new Date(s)) / 86400000) + 1);
}
// Keep end date following start date + number of days.
watch(
  () => [form.value.start_date, days.value],
  ([s, n]) => {
    if (s) form.value.end_date = addDays(s, Math.max(1, Number(n) || 1) - 1);
  }
);

let timer = null;
watch(
  () => [form.value.start_date, form.value.end_date, form.value.all_day, form.value.start_time, form.value.end_time, form.value.venue, form.value.service_relation, form.value.status, noDate.value, dates.value, eachDay.value],
  () => {
    clearTimeout(timer);
    timer = setTimeout(check, 350);
  }
);

let checkSeq = 0;
async function check() {
  if (!props.isOpen || readOnly.value) return;
  if (noDate.value || (!form.value.start_date && !severalDays.value)) {
    checkSeq++;
    checking.value = false;
    conflicts.value = [];
    return;
  }
  const seq = ++checkSeq;
  checking.value = true;
  let found = [];
  try {
    const list = severalDays.value ? occasions.value.map(onDays) : [form.value];
    found = (await Promise.all(list.map((d) => call(API + "check_activity", { data: JSON.stringify(d) })))).flat();
  } catch {}
  if (seq !== checkSeq) return; // a later check is on its way
  conflicts.value = found;
  checking.value = false;
}

const serviceConflicts = computed(() => conflicts.value.filter((c) => c.kind === "service"));
const venueConflicts = computed(() => conflicts.value.filter((c) => c.kind === "venue"));
const blocked = computed(
  () => venueConflicts.value.length > 0 || (form.value.service_relation === "Separate from worship service" && serviceConflicts.value.length > 0)
);

async function save() {
  errorMsg.value = "";
  if (!form.value.title?.trim() || !form.value.department || (!noDate.value && !form.value.start_date)) {
    errorMsg.value = "Fill in the title, department and date, or tick “No date yet”.";
    return;
  }
  if (severalDays.value) return saveSeveral();
  saving.value = true;
  try {
    const saved = await call(API + "save_activity", { data: JSON.stringify(payload()) });
    emit("saved", saved);
  } catch (e) {
    errorMsg.value = e.messages?.join(" ") || e.message;
  } finally {
    saving.value = false;
  }
}

/** One event after another. If one is refused, the saved ones are kept and
 * only the days still to be saved stay in the form. */
async function saveSeveral() {
  const todo = [...occasions.value];
  const total = todo.length;
  saving.value = true;
  let saved;
  try {
    while (todo.length) {
      saved = await call(API + "save_activity", { data: JSON.stringify(onDays(todo[0])) });
      todo.shift();
    }
    emit("saved", saved);
  } catch (e) {
    const done = total - todo.length;
    errorMsg.value = `${done ? `Saved ${done} of ${total}. ` : ""}${fmtRun(todo[0])}: ${e.messages?.join(" ") || e.message}`;
    if (done) {
      emit("partial");
      dates.value = dates.value.filter((d) => d >= todo[0].start);
      if (dates.value.length === 1) chooseOneDate();
    }
  } finally {
    saving.value = false;
  }
}

async function remove() {
  if (!confirm(`Delete “${form.value.title}”? To keep a record of it, set the status to Cancelled instead.`)) return;
  saving.value = true;
  try {
    await call(API + "delete_activity", { name: form.value.name });
    emit("deleted", form.value.name);
  } catch (e) {
    errorMsg.value = e.message;
  } finally {
    saving.value = false;
  }
}

async function decide(decision) {
  const remarks = decision === "Declined" ? prompt("Reason (shown to the planner):") : "";
  if (decision === "Declined" && remarks === null) return;
  saving.value = true;
  try {
    const saved = await call(API + "decide_service_replacement", { name: form.value.name, decision, remarks });
    emit("saved", saved);
  } catch (e) {
    errorMsg.value = e.message;
  } finally {
    saving.value = false;
  }
}

async function addVenue() {
  const v = newVenue.value;
  if (!v?.name?.trim()) return;
  try {
    const name = await call(API + "add_venue", { venue_name: v.name.trim(), on_premises: v.on_premises ? 1 : 0 });
    props.options.venues?.push({ name, on_premises: v.on_premises ? 1 : 0 });
    form.value.venue = name;
    newVenue.value = null;
  } catch (e) {
    errorMsg.value = e.message;
  }
}
</script>

<template>
  <Teleport to="body">
    <div v-if="isOpen" class="fixed inset-0 z-[60] flex items-end sm:items-center justify-center sm:p-4">
      <div class="absolute inset-0 bg-gray-900/40 backdrop-blur-sm" @click="!saving && emit('close')" />
      <div class="relative bg-white rounded-t-2xl sm:rounded-2xl shadow-2xl w-full max-w-xl p-5 anim-pop max-h-[92dvh] overflow-y-auto">
        <div class="flex items-start justify-between gap-3 mb-4">
          <div class="min-w-0">
            <h3 class="text-base font-bold text-gray-900">{{ activity ? (readOnly ? "Activity" : "Edit activity") : "New activity" }}</h3>
            <p v-if="activity" class="text-xs text-gray-500 mt-0.5">{{ fmtRange(activity) }}</p>
            <p v-if="activity?.regular_activity" class="text-[11px] text-gray-400 mt-0.5">Generated from a regular activity. Editing it keeps it when the dates are regenerated.</p>
          </div>
          <button type="button" class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:text-gray-600 hover:bg-gray-100 shrink-0" aria-label="Close" @click="!saving && emit('close')">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>

        <fieldset :disabled="readOnly || saving" class="space-y-3">
          <label class="block">
            <span class="text-xs font-semibold text-gray-600">Title</span>
            <input v-model="form.title" type="text" class="cm-field mt-1" placeholder="e.g. YP Retreat" />
          </label>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <span class="text-xs font-semibold text-gray-600">Department</span>
              <SearchSelect v-model="form.department" :options="departmentOptions" placeholder="Search departments" :clearable="false" class="mt-1" />
            </div>
            <div>
              <span class="text-xs font-semibold text-gray-600">Status</span>
              <SearchSelect v-model="form.status" :options="statusOptions.map((s) => ({ value: s, label: s }))" :clearable="false" class="mt-1" />
            </div>
          </div>

          <div v-if="severalDays" class="p-3 rounded-xl bg-brand-50 ring-1 ring-brand-100 text-sm text-gray-800 space-y-2">
            <div class="flex items-center justify-between gap-2">
              <p class="font-semibold">{{ dates.length }} days picked</p>
              <button type="button" class="text-xs font-semibold text-brand-700 hover:underline" @click="chooseOneDate">Choose one date instead</button>
            </div>
            <template v-if="runs.length < dates.length">
              <label class="flex items-start gap-2"><input v-model="eachDay" type="radio" :value="false" class="mt-0.5" /> {{ runsText }}</label>
              <label class="flex items-start gap-2"><input v-model="eachDay" type="radio" :value="true" class="mt-0.5" /> {{ dates.length }} separate events, one on each day</label>
            </template>
            <p v-else>{{ dates.length }} separate events: {{ dates.map((d) => fmtDate(d, { weekday: "short", month: "short", day: "numeric" })).join(", ") }}</p>
            <p v-if="occasions.length > 1 && form.budget" class="text-xs text-gray-600">The budget is for each event.</p>
          </div>
          <label v-else class="flex items-center gap-2 text-sm text-gray-700">
            <input v-model="noDate" type="checkbox" class="rounded border-gray-300" /> No date yet <span class="text-[11px] text-gray-400">(still tentative; set the date later)</span>
          </label>
          <label v-if="noDate" class="block">
            <span class="text-xs font-semibold text-gray-600">Planned for</span>
            <select v-model.number="planYear" class="cm-field cm-select mt-1">
              <option v-for="y in yearOptions" :key="y" :value="y">{{ y }}</option>
            </select>
          </label>
          <div v-if="!noDate && !severalDays" class="grid grid-cols-2 gap-3">
            <label class="block">
              <span class="text-xs font-semibold text-gray-600">Date</span>
              <input v-model="form.start_date" type="date" class="cm-field mt-1" />
            </label>
            <label class="block">
              <span class="text-xs font-semibold text-gray-600">Number of days</span>
              <input v-model.number="days" type="number" min="1" max="30" class="cm-field mt-1" />
            </label>
          </div>

          <div v-if="!noDate" class="flex items-center gap-4 flex-wrap">
            <label class="inline-flex items-center gap-2 text-sm text-gray-700">
              <input v-model="form.all_day" type="checkbox" :true-value="1" :false-value="0" class="rounded border-gray-300" /> All day
            </label>
            <template v-if="!form.all_day">
              <input v-model="form.start_time" type="time" class="cm-field !w-32" aria-label="Start time" />
              <span class="text-gray-400 text-sm">to</span>
              <input v-model="form.end_time" type="time" class="cm-field !w-32" aria-label="End time" />
              <button v-if="form.start_time || form.end_time" type="button" class="text-xs font-semibold text-gray-500 hover:text-gray-700" @click="form.start_time = form.end_time = ''">Clear</button>
              <span v-else class="text-[11px] text-gray-400">Time not set: not checked for clashes</span>
            </template>
          </div>

          <div class="space-y-2">
            <div class="grid grid-cols-3 gap-3">
              <div>
                <span class="text-xs font-semibold text-gray-600">Budget</span>
                <MathInput v-if="!form.sponsored" v-model="form.budget" class="mt-1" />
                <p v-else class="cm-field mt-1 flex items-center text-sm text-gray-400 bg-gray-50">Sponsored</p>
              </div>
              <label class="block">
                <span class="text-xs font-semibold text-gray-600">Headcount</span>
                <input v-model.number="form.headcount" type="number" min="0" class="cm-field mt-1" />
              </label>
              <label class="flex items-end gap-2 pb-3 text-sm text-gray-700">
                <input v-model="form.transport_needed" type="checkbox" :true-value="1" :false-value="0" class="rounded border-gray-300" /> Transport
              </label>
            </div>
            <label class="inline-flex items-center gap-2.5 text-sm text-gray-700 cursor-pointer select-none">
              <button type="button" role="switch" :aria-checked="!!form.sponsored"
                      class="relative inline-flex h-5 w-9 shrink-0 rounded-full transition-colors"
                      :class="form.sponsored ? 'bg-brand-600' : 'bg-gray-300'"
                      @click="form.sponsored = form.sponsored ? 0 : 1">
                <span class="absolute top-0.5 left-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform" :class="form.sponsored ? 'translate-x-4' : ''" />
              </button>
              <span>Sponsored <span class="text-[11px] text-gray-400">(someone pledged to cover it, so no church budget)</span></span>
            </label>
            <div v-if="form.sponsored" class="grid grid-cols-2 gap-3 p-3 rounded-xl bg-amber-50/60 ring-1 ring-amber-100">
              <label class="block">
                <span class="text-xs font-semibold text-gray-600">Sponsored by</span>
                <input v-model="form.sponsored_by" type="text" class="cm-field mt-1" placeholder="Name of the person or group" />
              </label>
              <div>
                <span class="text-xs font-semibold text-gray-600">Pledged amount</span>
                <MathInput v-model="form.pledged_amount" class="mt-1" />
              </div>
            </div>
          </div>

          <div class="grid grid-cols-2 gap-3">
            <div>
              <span class="text-xs font-semibold text-gray-600">Venue</span>
              <SearchSelect v-model="form.venue" :options="(options.venues || []).map((v) => ({ value: v.name, label: v.name, hint: v.on_premises ? 'In church' : '' }))"
                            placeholder="Off-site / to be decided" class="mt-1" />
              <button v-if="!readOnly && !newVenue" type="button" class="mt-1 text-[11px] font-semibold text-brand-700 hover:underline" @click="newVenue = { name: '', on_premises: 0 }">+ New venue</button>
            </div>
            <label class="block">
              <span class="text-xs font-semibold text-gray-600">Place details</span>
              <input v-model="form.location_details" type="text" class="cm-field mt-1" placeholder="e.g. Tanay, Rizal" />
            </label>
          </div>
          <div v-if="newVenue" class="flex items-center gap-2 p-2 rounded-xl bg-gray-50">
            <input v-model="newVenue.name" type="text" class="cm-field !h-9" placeholder="Venue name" />
            <label class="inline-flex items-center gap-1 text-xs text-gray-600 shrink-0"><input v-model="newVenue.on_premises" type="checkbox" /> In church</label>
            <AppButton size="sm" @click="addVenue">Add</AppButton>
            <AppButton size="sm" variant="ghost" @click="newVenue = null">Cancel</AppButton>
          </div>

          <div>
            <span class="text-xs font-semibold text-gray-600">Worship service</span>
            <SearchSelect v-model="form.service_relation" :options="RELATIONS" :clearable="false" class="mt-1" />
          </div>

          <div>
            <span class="text-xs font-semibold text-gray-600">Description</span>
            <MarkdownEditor v-model="form.details" class="mt-1" :disabled="readOnly || saving" placeholder="What's planned… Type “- ” for a list." />
          </div>
          <label class="block">
            <span class="text-xs font-semibold text-gray-600">Notes <span class="font-normal text-gray-400">(signed-in accounts only)</span></span>
            <textarea v-model="form.notes" rows="2" class="cm-field mt-1 !h-auto py-2" />
          </label>
          <label class="inline-flex items-center gap-2 text-sm text-gray-700">
            <input v-model="form.is_public" type="checkbox" :true-value="1" :false-value="0" class="rounded border-gray-300" /> Show to the public once the year is published (title, department, date, time and place only)
          </label>
        </fieldset>

        <!-- Conflicts -->
        <div v-if="!readOnly" class="mt-4 space-y-2" aria-live="polite">
          <div v-if="venueConflicts.length" class="p-3 rounded-xl bg-red-50 text-red-800 text-xs">
            <p class="font-bold mb-1">Venue already taken</p>
            <p v-for="(c, i) in venueConflicts" :key="'v' + i">{{ c.message }}</p>
          </div>
          <div v-if="serviceConflicts.length" class="p-3 rounded-xl text-xs"
               :class="form.service_relation === REPLACES ? 'bg-amber-50 text-amber-900' : 'bg-red-50 text-red-800'">
            <p class="font-bold mb-1">{{ form.service_relation === REPLACES ? "Replaces a worship service — needs the pastor's approval" : "Overlaps a worship service" }}</p>
            <p v-for="(c, i) in serviceConflicts" :key="'s' + i">{{ c.message }}</p>
            <p v-if="form.service_relation !== REPLACES" class="mt-1">Change the time, mark it as part of the service, or ask the pastor to let it replace the service.</p>
          </div>
          <p v-if="!conflicts.length && !noDate && form.start_date && !checking" class="text-xs text-emerald-700 font-semibold">No conflicts.</p>
        </div>

        <!-- Pastor approval -->
        <div v-if="activity?.service_relation === REPLACES" class="mt-3 p-3 rounded-xl bg-indigo-50 text-indigo-900 text-xs">
          <p><span class="font-bold">Pastor's approval:</span> {{ activity.pastor_approval || "Not requested yet" }}<span v-if="activity.approved_by"> · {{ activity.approved_by }}</span></p>
          <p v-if="activity.approval_remarks" class="mt-0.5">“{{ activity.approval_remarks }}”</p>
          <div v-if="options.is_pastor" class="mt-2 flex gap-2">
            <AppButton size="sm" :disabled="saving" @click="decide('Approved')">Approve</AppButton>
            <AppButton size="sm" variant="secondary" :disabled="saving" @click="decide('Declined')">Decline</AppButton>
          </div>
        </div>

        <div v-if="errorMsg" class="mt-3 p-2.5 rounded-xl bg-red-50 text-red-700 text-xs font-semibold">{{ errorMsg }}</div>

        <div class="mt-5 flex items-center justify-between gap-2">
          <div class="flex items-center gap-1">
            <AppButton v-if="activity?.name && !readOnly" variant="ghost" size="sm" class="!text-red-600" :disabled="saving" @click="remove">Delete</AppButton>
            <router-link v-if="activity?.name && session.isPlanningAdmin" :to="{ name: 'CalendarLog', query: { activity: activity.name } }" class="px-2 text-xs font-semibold text-gray-500 hover:text-gray-900 hover:underline">History</router-link>
          </div>
          <div class="flex gap-2">
            <AppButton variant="secondary" :disabled="saving" @click="emit('close')">{{ readOnly ? "Close" : "Cancel" }}</AppButton>
            <AppButton v-if="!readOnly" :loading="saving" :disabled="blocked" @click="save">{{ severalDays && occasions.length > 1 ? `Save ${occasions.length} events` : "Save" }}</AppButton>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
