<script setup>
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import AppButton from "@/components/AppButton.vue";
import { WEEKDAYS, fmtDate, fmtTime } from "@/utils/calendar";

/**
 * The weekly worship services: how many there are on Sunday (or any other
 * day) and their times. Activities may not overlap a service unless they
 * are part of it, so changing a time can create clashes; those are listed
 * after saving. Finance Team, the pastor and Pasig Admin edit.
 */
const emit = defineEmits(["close", "saved"]);
const API = "church_management.api.church_calendar.";

const rows = ref([]);
const venues = ref([]);
const canEdit = ref(false);
const loading = ref(true);
const busy = ref(false);
const errorMsg = ref("");
const clashes = ref(null);

async function load() {
  loading.value = true;
  try {
    const res = await call(API + "get_services");
    rows.value = res.services.map((s) => ({ ...s }));
    venues.value = res.venues;
    canEdit.value = res.can_edit;
  } catch (e) {
    errorMsg.value = e.message;
  } finally {
    loading.value = false;
  }
}
onMounted(load);

const sundays = computed(() => rows.value.filter((s) => s.weekday === "Sunday" && s.active).length);

function add() {
  const last = rows.value.filter((s) => s.weekday === "Sunday").at(-1);
  rows.value.push({
    name: null, service_name: "", weekday: "Sunday", venue: last?.venue || "Church", active: 1,
    start_time: last?.end_time || "13:00", end_time: "",
  });
}
function remove(i) {
  rows.value.splice(i, 1);
}

async function save() {
  errorMsg.value = "";
  for (const s of rows.value) {
    if (!s.service_name.trim()) return (errorMsg.value = "Give every service a name, e.g. Second Morning Worship.");
    if (!s.start_time || !s.end_time || s.end_time <= s.start_time) return (errorMsg.value = `${s.service_name}: the end time must be after the start time.`);
  }
  busy.value = true;
  try {
    const res = await call(API + "save_services", { services: JSON.stringify(rows.value) });
    rows.value = res.services.map((s) => ({ ...s }));
    clashes.value = res.clashes;
    emit("saved");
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
      <div class="relative bg-white rounded-t-2xl sm:rounded-2xl shadow-2xl w-full max-w-2xl anim-pop max-h-[92dvh] flex flex-col">
        <div class="px-5 pt-5 pb-3 border-b border-gray-100 flex items-start justify-between gap-3">
          <div>
            <h3 class="text-base font-bold text-gray-900">Worship services</h3>
            <p class="text-xs text-gray-500 mt-0.5">{{ sundays }} {{ sundays === 1 ? "service" : "services" }} every Sunday. Activities may not overlap a service unless they're part of it.</p>
          </div>
          <button type="button" class="w-8 h-8 rounded-lg flex items-center justify-center text-gray-400 hover:text-gray-600 hover:bg-gray-100 shrink-0" aria-label="Close" @click="!busy && emit('close')">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>

        <div class="px-5 py-4 min-h-0 flex-1 overflow-y-auto overscroll-contain space-y-2">
          <div v-if="loading" class="h-32 rounded-xl bg-gray-50 animate-pulse" />
          <template v-else>
            <div v-for="(s, i) in rows" :key="s.name || 'new' + i"
                 class="p-3 rounded-xl ring-1 grid grid-cols-2 sm:grid-cols-[1fr_7rem_8.5rem_8.5rem_auto] gap-2 items-end"
                 :class="s.active ? 'ring-gray-200' : 'ring-gray-100 bg-gray-50 opacity-70'">
              <label class="block col-span-2 sm:col-span-1"><span class="text-[11px] font-semibold text-gray-500">Service</span>
                <input v-model="s.service_name" class="cm-field !h-10 mt-0.5" :disabled="!canEdit || s.locked" placeholder="e.g. Second Morning Worship" />
              </label>
              <label class="block"><span class="text-[11px] font-semibold text-gray-500">Day</span>
                <select v-model="s.weekday" class="cm-field cm-select !h-10 mt-0.5" :disabled="!canEdit"><option v-for="w in WEEKDAYS" :key="w">{{ w }}</option></select>
              </label>
              <label class="block"><span class="text-[11px] font-semibold text-gray-500">Starts</span>
                <input v-model="s.start_time" type="time" class="cm-field !h-10 mt-0.5" :disabled="!canEdit" />
              </label>
              <label class="block"><span class="text-[11px] font-semibold text-gray-500">Ends</span>
                <input v-model="s.end_time" type="time" class="cm-field !h-10 mt-0.5" :disabled="!canEdit" />
              </label>
              <div class="flex items-center gap-1 h-10">
                <label class="inline-flex items-center gap-1.5 text-xs text-gray-600 px-1" :title="s.active ? 'On the calendar' : 'Switched off'">
                  <input v-model="s.active" type="checkbox" :true-value="1" :false-value="0" class="rounded border-gray-300" :disabled="!canEdit" /> On
                </label>
                <button v-if="canEdit && !s.locked" type="button" class="w-8 h-8 rounded-lg text-gray-400 hover:text-red-600 hover:bg-red-50" :aria-label="`Remove ${s.service_name || 'service'}`" @click="remove(i)">
                  <svg class="w-4 h-4 mx-auto" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
                </button>
              </div>
              <p v-if="s.locked" class="col-span-full text-[10px] text-gray-400 -mt-1">Used by the music team schedule, so it keeps its name; switch it off instead of removing it.</p>
            </div>
            <AppButton v-if="canEdit" size="sm" variant="secondary" @click="add">+ Add a service</AppButton>
            <p v-if="!canEdit" class="text-xs text-gray-400">Finance Team, the pastor or Pasig Admin changes the services.</p>

            <div v-if="clashes" class="p-3 rounded-xl text-xs" :class="clashes.length ? 'bg-amber-50 text-amber-900' : 'bg-emerald-50 text-emerald-900'" role="status">
              <p class="font-bold">Saved. {{ clashes.length ? `${clashes.length} upcoming ${clashes.length === 1 ? "activity now overlaps" : "activities now overlap"} a service:` : "No upcoming activity overlaps a service." }}</p>
              <ul v-if="clashes.length" class="mt-1 space-y-0.5 max-h-32 overflow-y-auto">
                <li v-for="c in clashes" :key="c.name">{{ fmtDate(c.start_date) }} · {{ c.title }} ({{ c.department }})</li>
              </ul>
            </div>
          </template>
        </div>

        <div class="px-5 py-3 border-t border-gray-100">
          <div v-if="errorMsg" class="mb-2 p-2.5 rounded-xl bg-red-50 text-red-700 text-xs font-semibold">{{ errorMsg }}</div>
          <div class="flex items-center justify-between gap-2">
            <p class="text-[11px] text-gray-400 hidden sm:block">
              <template v-for="(s, i) in rows.filter((x) => x.active && x.weekday === 'Sunday')" :key="i">{{ i ? " · " : "" }}{{ fmtTime(s.start_time) }}</template>
            </p>
            <div class="flex gap-2 ml-auto">
              <AppButton variant="secondary" :disabled="busy" @click="emit('close')">{{ canEdit && !clashes ? "Cancel" : "Close" }}</AppButton>
              <AppButton v-if="canEdit" :loading="busy" @click="save">Save services</AppButton>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
