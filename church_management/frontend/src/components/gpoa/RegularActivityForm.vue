<script setup>
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { call } from "@/composables/useFrappeApi";
import MathInput from "@/components/MathInput.vue";
import AppButton from "@/components/AppButton.vue";
import { MONTHS, RELATIONS, REPEATS, WEEKDAYS, WEEK_CHOICES, fmtDate, peso, repeatStep, todayIso } from "@/utils/calendar";
// The editor (Tiptap) is large; load it only when a form opens.
const MarkdownEditor = defineAsyncComponent(() => import("@/components/MarkdownEditor.vue"));

/**
 * Add or edit a GPOA regular activity (the "Regular Activities" sheet: how
 * often, department, description, budget). Saving puts its dates on the
 * calendar straight away; the preview shows those dates and any that would
 * clash with a worship service or a taken venue.
 */
const props = defineProps({
  rule: { type: Object, default: null }, // existing row, or null for new
  defaults: { type: Object, default: () => ({}) }, // e.g. { weekday, weeks_of_month, start_month }
  year: { type: Number, required: true },
  gpoa: { type: String, default: null }, // null: the server finds the year's GPOA
  departments: { type: Array, default: () => [] },
  venues: { type: Array, default: () => [] },
});
const emit = defineEmits(["close", "saved"]);
const API = "church_management.api.gpoa.";

const blank = () => ({
  department: props.departments.length === 1 ? props.departments[0] : "",
  description: "", details: "", active: 1, on_calendar: 1,
  frequency: "Monthly", repeat_every: 2, repeat_unit: "Months",
  weekday: "Sunday", weeks_of_month: "1", start_month: 1, months: "",
  all_day: 0, start_time: "13:00", end_time: "15:00", venue: "Church",
  service_relation: "Separate from worship service", budget_per_occurrence: null,
});
const form = ref({
  ...blank(),
  ...props.defaults,
  ...(props.rule || {}),
});
form.value.start_time = form.value.start_time?.slice(0, 5) || "";
form.value.end_time = form.value.end_time?.slice(0, 5) || "";
form.value.all_day = form.value.all_day ? 1 : 0;
form.value.repeat_every ||= 2;
form.value.repeat_unit ||= "Months";
form.value.details ||= "";
const busy = ref(false);
const errorMsg = ref("");

const step = computed(() => repeatStep(form.value));
const monthBased = computed(() => step.value.unit === "month");
const yearly = computed(() => monthBased.value && step.value.every >= 12);

// ---------- weeks of the month (several = n× a month)
const weeks = computed(() => String(form.value.weeks_of_month || "").toLowerCase().match(/last|\d/g) || []);
function toggleWeek(w) {
  const s = new Set(weeks.value);
  if (s.has(w)) {
    if (s.size === 1) return; // at least one week
    s.delete(w);
  } else s.add(w);
  const order = ["1", "2", "3", "4", "5", "last"];
  form.value.weeks_of_month = order.filter((x) => s.has(x)).join(",");
}
watch(monthBased, (m) => {
  if (m && !weeks.value.length) form.value.weeks_of_month = "1";
});

// ---------- specific months
const pickMonths = ref(!!String(form.value.months || "").match(/\d/));
const months = computed(() => (String(form.value.months || "").match(/\d+/g) || []).map(Number));
function toggleMonth(m) {
  const s = new Set(months.value);
  s.has(m) ? s.delete(m) : s.add(m);
  form.value.months = [...s].sort((a, b) => a - b).join(",");
}
watch(pickMonths, (on) => {
  if (!on) form.value.months = "";
});

// ---------- preview (dates, words, clashes)
const preview = ref({ dates: [], label: "", when: "", clashes: [] });
let timer;
watch(
  () => [
    form.value.frequency, form.value.repeat_every, form.value.repeat_unit, form.value.weekday, form.value.weeks_of_month,
    form.value.start_month, form.value.months, form.value.all_day, form.value.start_time, form.value.end_time,
    form.value.venue, form.value.service_relation, form.value.on_calendar,
  ],
  () => {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      try {
        preview.value = await call(API + "preview_regular", { data: JSON.stringify(payload()), year: props.year });
      } catch {
        preview.value = { dates: [], label: "", when: "", clashes: [] };
      }
    }, 250);
  },
  { immediate: true }
);
const clashDates = computed(() => new Set(preview.value.clashes.map((c) => c.date)));
const annual = computed(() => (Number(form.value.budget_per_occurrence) || 0) * preview.value.dates.length);
const today = todayIso();

function payload() {
  const f = form.value;
  return {
    ...f,
    gpoa: props.gpoa || undefined,
    year: props.year,
    start_time: f.all_day ? null : f.start_time || null,
    end_time: f.all_day ? null : f.end_time || null,
    months: pickMonths.value ? f.months : "",
    budget_per_occurrence: Number(f.budget_per_occurrence) || 0,
  };
}

async function save() {
  errorMsg.value = "";
  const f = form.value;
  if (!f.department || !f.description?.trim()) {
    errorMsg.value = "Choose the department and name the activity.";
    return;
  }
  if (!f.all_day && !f.start_time !== !f.end_time) {
    errorMsg.value = "Set both the start and end time, or leave both blank if the time isn't set yet.";
    return;
  }
  busy.value = true;
  try {
    const res = await call(API + "save_regular", { data: JSON.stringify(payload()) });
    emit("saved", res);
  } catch (e) {
    errorMsg.value = e.messages?.join(" ") || e.message;
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-[60] flex items-end sm:items-center justify-center sm:p-4">
      <div class="absolute inset-0 bg-gray-900/40 backdrop-blur-sm" @click="!busy && emit('close')" />
      <div class="relative bg-white rounded-t-2xl sm:rounded-2xl shadow-2xl w-full max-w-2xl anim-pop max-h-[94dvh] flex flex-col">
        <div class="flex items-start justify-between gap-3 px-5 pt-5 pb-3 border-b border-gray-100">
          <div>
            <h3 class="text-base font-bold text-gray-900">{{ rule?.name ? "Edit regular activity" : "New regular activity" }}</h3>
            <p class="text-xs text-gray-500 mt-0.5">GPOA {{ year }} · repeats through the year; saving puts it on the calendar.</p>
          </div>
          <button type="button" class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:text-gray-600 hover:bg-gray-100 shrink-0" aria-label="Close" @click="!busy && emit('close')">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>

        <div class="min-h-0 flex-1 overflow-y-auto overscroll-contain" data-scroll>
        <fieldset :disabled="busy" class="px-5 py-4 space-y-5 min-w-0">
          <!-- 1. How often -->
          <section>
            <p class="text-xs font-bold text-gray-700 mb-2">Repeats</p>
            <div class="grid grid-cols-2 sm:grid-cols-3 gap-1.5" role="radiogroup" aria-label="Repeats">
              <button v-for="r in REPEATS" :key="r.value" type="button" role="radio" :aria-checked="form.frequency === r.value"
                      class="text-left px-3 py-2 rounded-xl ring-1 transition"
                      :class="form.frequency === r.value ? 'bg-brand-50 ring-brand-500 text-brand-900' : 'bg-white ring-gray-200 text-gray-700 hover:ring-gray-300'"
                      @click="form.frequency = r.value">
                <span class="block text-sm font-semibold leading-5">{{ r.label }}</span>
                <span v-if="r.hint" class="block text-[11px] text-gray-500 leading-4">{{ r.hint }}</span>
              </button>
            </div>
            <div v-if="form.frequency === 'Custom'" class="mt-2 flex items-center gap-2 text-sm text-gray-700">
              Every
              <input v-model.number="form.repeat_every" type="number" min="1" :max="form.repeat_unit === 'Weeks' ? 52 : 12" class="cm-field !w-20 !h-9 text-center" aria-label="Every how many" />
              <select v-model="form.repeat_unit" class="cm-field cm-select !w-32 !h-9" aria-label="Weeks or months">
                <option>Weeks</option><option>Months</option>
              </select>
            </div>

            <div class="mt-3 grid sm:grid-cols-[10rem_1fr] gap-3 items-start">
              <label class="block"><span class="text-xs font-semibold text-gray-600">Day</span>
                <select v-model="form.weekday" class="cm-field cm-select mt-1"><option v-for="w in WEEKDAYS" :key="w">{{ w }}</option></select>
              </label>
              <div v-if="monthBased">
                <span class="text-xs font-semibold text-gray-600">Which {{ form.weekday }}<template v-if="weeks.length > 1"> · {{ preview.label }}</template></span>
                <div class="mt-1 flex flex-wrap gap-1.5" role="group" aria-label="Weeks of the month">
                  <button v-for="w in WEEK_CHOICES" :key="w.value" type="button" :aria-pressed="weeks.includes(w.value)"
                          class="h-11 min-w-[3.25rem] px-3 rounded-xl text-sm font-semibold ring-1 transition"
                          :class="weeks.includes(w.value) ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-gray-600 ring-gray-200 hover:ring-gray-300'"
                          @click="toggleWeek(w.value)">{{ w.label }}</button>
                </div>
                <p class="text-[11px] text-gray-400 mt-1">Pick more than one for twice or 3× a month.</p>
              </div>
            </div>

            <div v-if="!pickMonths && !(monthBased && step.every === 1)" class="mt-3">
              <label class="block w-44"><span class="text-xs font-semibold text-gray-600">{{ yearly ? "Month" : "Starting from" }}</span>
                <select v-model.number="form.start_month" class="cm-field cm-select mt-1"><option v-for="(m, i) in MONTHS" :key="m" :value="i + 1">{{ m }}</option></select>
              </label>
            </div>
            <div class="mt-2">
              <label class="inline-flex items-center gap-2 text-xs text-gray-600">
                <input v-model="pickMonths" type="checkbox" class="rounded border-gray-300" /> Only in specific months
              </label>
              <div v-if="pickMonths" class="mt-1.5 grid grid-cols-6 sm:grid-cols-12 gap-1">
                <button v-for="(m, i) in MONTHS" :key="m" type="button" :aria-pressed="months.includes(i + 1)"
                        class="h-9 rounded-lg text-xs font-semibold ring-1"
                        :class="months.includes(i + 1) ? 'bg-brand-600 text-white ring-brand-600' : 'bg-white text-gray-600 ring-gray-200'"
                        @click="toggleMonth(i + 1)">{{ m.slice(0, 3) }}</button>
              </div>
            </div>
          </section>

          <!-- 2. Who and what -->
          <section class="space-y-3">
            <div class="grid sm:grid-cols-2 gap-3">
              <label class="block"><span class="text-xs font-semibold text-gray-600">Department</span>
                <select v-model="form.department" class="cm-field cm-select mt-1">
                  <option value="" disabled>Choose…</option>
                  <option v-for="d in departments" :key="d" :value="d">{{ d }}</option>
                  <option v-if="form.department && !departments.includes(form.department)" :value="form.department">{{ form.department }}</option>
                </select>
              </label>
              <label class="block"><span class="text-xs font-semibold text-gray-600">Activity</span>
                <input v-model="form.description" class="cm-field mt-1" placeholder="e.g. Regular Fellowship" maxlength="140" />
              </label>
            </div>
            <div>
              <span class="text-xs font-semibold text-gray-600">Description</span>
              <MarkdownEditor v-model="form.details" class="mt-1" :disabled="busy" />
            </div>
          </section>

          <!-- 3. Budget -->
          <section class="grid sm:grid-cols-2 gap-3 items-end">
            <label class="block"><span class="text-xs font-semibold text-gray-600">Budget each time</span>
              <MathInput v-model="form.budget_per_occurrence" class="mt-1" />
            </label>
            <div class="h-11 px-3.5 rounded-xl bg-gray-50 flex items-center justify-between text-sm">
              <span class="text-gray-500">× {{ preview.dates.length }} {{ preview.dates.length === 1 ? "time" : "times" }} in {{ year }}</span>
              <span class="font-bold tabular text-gray-900">{{ peso(annual) }}</span>
            </div>
          </section>

          <!-- 4. Time and place -->
          <section class="space-y-3">
            <div class="flex items-center gap-3 flex-wrap">
              <label class="inline-flex items-center gap-2 text-sm text-gray-700">
                <input v-model="form.all_day" type="checkbox" :true-value="1" :false-value="0" class="rounded border-gray-300" /> All day
              </label>
              <template v-if="!form.all_day">
                <input v-model="form.start_time" type="time" class="cm-field !w-32" aria-label="Start time" />
                <span class="text-gray-400 text-sm">to</span>
                <input v-model="form.end_time" type="time" class="cm-field !w-32" aria-label="End time" />
                <button v-if="form.start_time || form.end_time" type="button" class="text-xs font-semibold text-gray-500 hover:text-gray-700" @click="form.start_time = form.end_time = ''">Clear</button>
                <span v-else class="text-[11px] text-gray-400">Time not set: goes on the calendar without the worship-service and venue checks</span>
              </template>
            </div>
            <div class="grid sm:grid-cols-2 gap-3">
              <label class="block"><span class="text-xs font-semibold text-gray-600">Venue</span>
                <select v-model="form.venue" class="cm-field cm-select mt-1">
                  <option :value="null">Off-site / to be decided</option>
                  <option v-for="v in venues" :key="v.name" :value="v.name">{{ v.name }}</option>
                </select>
              </label>
              <label class="block"><span class="text-xs font-semibold text-gray-600">Worship service</span>
                <select v-model="form.service_relation" class="cm-field cm-select mt-1"><option v-for="r in RELATIONS" :key="r.value" :value="r.value">{{ r.label }}</option></select>
              </label>
            </div>
            <div class="flex flex-wrap gap-x-5 gap-y-2 text-sm text-gray-700">
              <label class="inline-flex items-center gap-2"><input v-model="form.on_calendar" type="checkbox" :true-value="1" :false-value="0" class="rounded border-gray-300" /> Show on calendar <span class="text-[11px] text-gray-400">(untick for budget-only lines like rent)</span></label>
              <label class="inline-flex items-center gap-2"><input v-model="form.active" type="checkbox" :true-value="1" :false-value="0" class="rounded border-gray-300" /> Active</label>
            </div>
          </section>

          <!-- Preview -->
          <section class="p-3 rounded-xl bg-gray-50 text-xs text-gray-600" aria-live="polite">
            <p class="font-bold text-gray-800">{{ preview.label || "…" }}<template v-if="preview.when"> · {{ preview.when }}</template> — {{ preview.dates.length }} dates in {{ year }}</p>
            <div class="mt-1.5 flex flex-wrap gap-1">
              <span v-for="d in preview.dates" :key="d" class="px-1.5 py-0.5 rounded-md tabular"
                    :class="clashDates.has(d) ? 'bg-red-100 text-red-700 font-semibold' : d < today ? 'bg-white text-gray-300' : 'bg-white text-gray-700 ring-1 ring-gray-200'"
                    :title="preview.clashes.find((c) => c.date === d)?.message">{{ fmtDate(d) }}</span>
              <span v-if="!preview.dates.length" class="text-gray-400">No dates.</span>
            </div>
            <div v-if="form.on_calendar && preview.clashes.length" class="mt-2 p-2 rounded-lg bg-red-50 text-red-800">
              <p class="font-bold">{{ preview.clashes.length }} {{ preview.clashes.length === 1 ? "date clashes" : "dates clash" }} and will be left off the calendar:</p>
              <p>{{ preview.clashes[0].message }}<template v-if="preview.clashes.length > 1"> (and {{ preview.clashes.length - 1 }} more)</template></p>
              <p class="mt-0.5">Change the time, or mark it part of the worship service.</p>
            </div>
            <p v-else-if="form.on_calendar && form.active" class="mt-1.5 text-gray-400">Dates from today on go on the calendar when you save. Past dates (grey) are left as they are.</p>
          </section>
        </fieldset>
        </div>

        <div class="px-5 py-3 border-t border-gray-100">
          <div v-if="errorMsg" class="mb-2 p-2.5 rounded-xl bg-red-50 text-red-700 text-xs font-semibold">{{ errorMsg }}</div>
          <div class="flex justify-end gap-2">
            <AppButton variant="secondary" :disabled="busy" @click="emit('close')">Cancel</AppButton>
            <AppButton :loading="busy" @click="save">{{ form.on_calendar && form.active ? "Save and add to calendar" : "Save" }}</AppButton>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
