<script setup>
import { computed, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import AppButton from "@/components/AppButton.vue";
import MarkdownView from "@/components/MarkdownView.vue";
import RegularActivityForm from "@/components/gpoa/RegularActivityForm.vue";
import { deptColor, fmtDate, fmtTime, peso } from "@/utils/calendar";

/** Recurring department activities (the GPOA "Regular Activities" sheet).
 * Each rule's annual budget is its budget per time × the dates it produces
 * in the year. Saving a rule puts its dates on the calendar. */
const props = defineProps({ data: { type: Object, required: true } });
const emit = defineEmits(["changed"]);

const API = "church_management.api.gpoa.";
const groups = computed(() => {
  const out = {};
  for (const r of props.data.regular) (out[r.department] ||= []).push(r);
  return Object.entries(out).sort(([a], [b]) => a.localeCompare(b));
});
const total = computed(() => props.data.regular.filter((r) => r.active).reduce((s, r) => s + (r.annual_budget || 0), 0));
const departments = computed(() => props.data.my_departments ?? props.data.departments);
const canAdd = computed(() => departments.value.length > 0);

// ---------- form
const editing = ref(null); // { rule } while the form is open
function openForm(r = null) {
  editing.value = { rule: r };
}
const result = ref(null);
function onSaved(res) {
  editing.value = null;
  result.value = { ...res.sync, title: res.row.description };
  emit("changed");
}

async function remove(r) {
  if (!confirm(`Delete “${r.description}”? Its upcoming calendar dates are removed too; past ones stay.`)) return;
  try {
    await call(API + "delete_regular", { name: r.name });
    emit("changed");
  } catch (e) {
    alert(e.message);
  }
}

// ---------- re-sync every rule
const busy = ref(false);
async function generate() {
  if (!confirm(`Bring the ${props.data.year} calendar in line with every regular activity you plan for, from today on? Dates edited by hand are kept.`)) return;
  busy.value = true;
  try {
    result.value = { ...(await call(API + "generate_dates", { gpoa: props.data.gpoa.name })), title: null };
    emit("changed");
  } catch (e) {
    alert(e.message);
  } finally {
    busy.value = false;
  }
}
const expanded = ref(new Set());
function toggle(name) {
  const s = new Set(expanded.value);
  s.has(name) ? s.delete(name) : s.add(name);
  expanded.value = s;
}
</script>

<template>
  <div>
    <div class="flex flex-wrap items-center justify-between gap-3 mb-3">
      <p class="text-xs text-gray-500">What departments do every week, month or quarter. {{ data.regular.length }} activities · {{ peso(total) }} a year.</p>
      <div class="flex gap-2">
        <AppButton size="sm" variant="secondary" :loading="busy" title="Re-create the calendar dates of every regular activity" @click="generate()">Refresh calendar</AppButton>
        <AppButton v-if="canAdd" size="sm" @click="openForm()">+ Activity</AppButton>
      </div>
    </div>

    <div v-if="result" class="mb-4 p-3 rounded-2xl text-xs" :class="result.skipped.length ? 'bg-amber-50 text-amber-900' : 'bg-emerald-50 text-emerald-900'" role="status">
      <div class="flex justify-between gap-2">
        <p class="font-bold">
          <template v-if="result.title">“{{ result.title }}” saved. </template>
          Calendar: {{ result.created }} added<template v-if="result.updated">, {{ result.updated }} updated</template><template v-if="result.removed">, {{ result.removed }} removed</template><template v-if="result.kept">, {{ result.kept }} hand-edited kept</template><template v-if="result.skipped.length">, {{ result.skipped.length }} skipped because of conflicts:</template><template v-else>.</template>
        </p>
        <button class="font-bold" aria-label="Dismiss" @click="result = null">✕</button>
      </div>
      <ul v-if="result.skipped.length" class="mt-1 space-y-0.5 max-h-40 overflow-y-auto">
        <li v-for="(s, i) in result.skipped" :key="i">{{ fmtDate(s.date) }} · {{ s.rule }} — {{ s.reason }}</li>
      </ul>
      <p v-if="result.skipped.length" class="mt-1">Give it a time that avoids the services, mark it part of the service, or add those dates by hand.</p>
    </div>

    <div v-if="!groups.length" class="p-8 text-center bg-white rounded-2xl border border-gray-200">
      <p class="text-sm text-gray-500">No regular activities yet.</p>
      <AppButton v-if="canAdd" size="sm" class="mt-3" @click="openForm()">+ Add the first one</AppButton>
    </div>
    <div v-for="[dept, rows] in groups" :key="dept" class="mb-4 bg-white rounded-2xl border border-gray-200 overflow-hidden">
      <div class="px-4 py-2 bg-gray-50 border-b border-gray-100 flex items-center gap-2">
        <span class="w-2 h-2 rounded-full" :class="deptColor(dept).dot" />
        <h3 class="text-xs font-bold text-gray-700">{{ dept }}</h3>
        <span class="ml-auto text-xs font-semibold text-gray-500 tabular">{{ peso(rows.filter((r) => r.active).reduce((s, r) => s + (r.annual_budget || 0), 0)) }}</span>
      </div>
      <div v-for="r in rows" :key="r.name" class="px-4 py-2.5 border-t border-gray-50 first:border-t-0" :class="r.active ? '' : 'opacity-50'">
        <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
          <div class="min-w-0 flex-1">
            <p class="text-sm font-semibold text-gray-900">
              <button v-if="r.details" type="button" class="text-left hover:underline" :aria-expanded="expanded.has(r.name)" @click="toggle(r.name)">{{ r.description }} <span class="text-gray-400 text-xs">{{ expanded.has(r.name) ? "▾" : "▸" }}</span></button>
              <template v-else>{{ r.description }}</template>
              <span v-if="!r.on_calendar" class="ml-1 text-[10px] font-bold uppercase text-gray-400">budget only</span>
              <span v-if="!r.active" class="ml-1 text-[10px] font-bold uppercase text-gray-400">inactive</span>
            </p>
            <p class="text-xs text-gray-500">
              <span class="font-semibold text-gray-700">{{ r.repeat_label }}</span> · {{ r.repeat_when }}<template v-if="r.start_time"> · {{ fmtTime(r.start_time.slice(0, 5)) }}–{{ fmtTime(r.end_time?.slice(0, 5)) }}</template><template v-if="r.venue"> · {{ r.venue }}</template>
            </p>
          </div>
          <div class="text-right text-xs tabular">
            <p class="font-semibold text-gray-800">{{ peso(r.annual_budget) }}</p>
            <p class="text-gray-400">{{ peso(r.budget_per_occurrence) }} × {{ r.occurrences }}</p>
          </div>
          <div class="text-xs text-gray-400 w-20 text-right">{{ r.on_calendar ? `${r.generated} on calendar` : "" }}</div>
          <div v-if="r.can_edit" class="flex gap-1">
            <AppButton size="sm" variant="ghost" @click="openForm(r)">Edit</AppButton>
            <AppButton size="sm" variant="ghost" class="!text-red-600" @click="remove(r)">Delete</AppButton>
          </div>
        </div>
        <MarkdownView v-if="r.details && expanded.has(r.name)" :text="r.details" class="mt-2 pl-3 border-l-2 border-gray-100" />
      </div>
    </div>

    <RegularActivityForm
      v-if="editing"
      :rule="editing.rule"
      :year="data.year"
      :gpoa="data.gpoa.name"
      :departments="departments"
      :venues="data.venues"
      @close="editing = null"
      @saved="onSaved"
    />
  </div>
</template>
