<script setup>
/**
 * Manage one Sunday: both lineups, the songs, and practice & notes, in tabs.
 * Open to whoever leads worship that day (morning or evening), Music Team
 * Leaders and the Administrator. Song and practice changes notify everyone
 * on that Sunday's lineup.
 */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useSessionStore } from "@/stores/session";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtLongDate, fmtTime, MONTHS, parseISO } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";
import SlotStatus from "@/components/music/SlotStatus.vue";
import AssignSheet from "@/components/music/AssignSheet.vue";
import SetlistEditor from "@/components/songs/SetlistEditor.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const props = defineProps({
  date: { type: String, required: true },
  tab: { type: String, default: "lineup" }, // lineup | songs | practice
});
const emit = defineEmits(["close", "changed"]);
const API = "church_management.api.music_schedule.";
const session = useSessionStore();

const day = ref(null);
const loading = ref(true);
const current = ref(props.tab);
const assigning = ref(null);
const busy = ref("");
const saving = ref(false);
const setlist = ref(null);
const form = ref({ practice: "", location: "", notes: "", legacy: "" });
const dirty = ref(false);

async function load(resetForm = false) {
  try {
    day.value = await call(API + "get_day", { sunday_date: props.date });
    const first = day.value.services[0] || {};
    setlist.value = first.setlist;
    if (resetForm || !dirty.value) {
      form.value = {
        practice: (first.practice_datetime || "").replace(" ", "T").slice(0, 16),
        location: first.practice_location || "",
        notes: first.worship_leader_notes || "",
        legacy: first.songs_text || "",
      };
      dirty.value = false;
    }
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(() => load(true));

const isPast = computed(() => day.value?.services?.[0]?.is_past);
const TABS = computed(() => [
  { id: "lineup", label: isPast.value ? "Attendance" : "Lineup" },
  { id: "songs", label: "Songs" },
  { id: "practice", label: "Practice & notes" },
]);

// Lineup
const canChange = (sl) => !isPast.value && (sl.role !== "Worship Lead" || session.isLeader) && sl.member !== session.churchMember;
function open(svc, sl) {
  if (!canChange(sl)) return;
  assigning.value = { date: svc.date, service: svc.service, time: svc.time, role: sl.role, slot_no: sl.slot_no, label: sl.label, member: sl.member };
}
const ATTEND = [
  { id: "present", label: "On time", on: "bg-emerald-600 text-white", off: "text-emerald-700 hover:bg-emerald-50" },
  { id: "late", label: "Late", on: "bg-amber-500 text-white", off: "text-amber-700 hover:bg-amber-50" },
  { id: "no_show", label: "Absent", on: "bg-rose-600 text-white", off: "text-rose-700 hover:bg-rose-50" },
];
async function attend(svc, sl, outcome) {
  busy.value = svc.key + sl.role + sl.slot_no;
  try {
    if (sl.attendance === outcome) {
      await call(API + "clear_attendance", { member: sl.member, sunday_date: svc.date, service_time: svc.service });
      sl.attendance = null;
    } else {
      await call(API + "log_attendance", { member: sl.member, sunday_date: svc.date, service_time: svc.service, outcome, music_role: sl.role });
      sl.attendance = outcome;
    }
    emit("changed");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = "";
  }
}

// Practice & notes
async function savePlan() {
  saving.value = true;
  const d = parseISO(props.date);
  try {
    const r = await call("church_management.api.music_team.set_worship_plan", {
      month: MONTHS[d.getMonth()],
      year: d.getFullYear(),
      sunday_date: props.date,
      songs: form.value.legacy,
      practice_datetime: form.value.practice ? form.value.practice.replace("T", " ") + ":00" : "",
      practice_location: form.value.location,
      worship_leader_notes: form.value.notes,
    });
    dirty.value = false;
    toast({ title: "Saved", body: r.notified ? `${r.notified} ${r.notified === 1 ? "person" : "people"} on this Sunday's lineup notified.` : "Nothing changed for the team." });
    emit("changed");
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}
function close() {
  emit("changed");
  emit("close");
}
</script>

<template>
  <MusicSheet eyebrow="Manage Sunday" :title="fmtLongDate(date)" size="xl" @close="close">
    <div class="-mx-1 mb-4 flex gap-1 overflow-x-auto px-1 scrollbar-hide" role="tablist">
      <button
        v-for="t in TABS" :key="t.id" role="tab"
        :aria-selected="current === t.id"
        class="shrink-0 rounded-xl px-3.5 py-2 text-sm font-semibold transition"
        :class="current === t.id ? 'bg-stone-900 text-white' : 'text-stone-600 hover:bg-stone-100'"
        @click="current = t.id"
      >{{ t.label }}<span v-if="t.id === 'practice' && dirty" class="ml-1.5 inline-block h-1.5 w-1.5 rounded-full bg-amber-400 align-middle" /></button>
    </div>

    <div v-if="loading" class="py-10 text-center text-sm text-stone-500">Loading…</div>

    <template v-else-if="day">
      <!-- Lineup / attendance -->
      <div v-show="current === 'lineup'">
        <p class="mb-3 text-[13px] text-stone-500">
          {{ isPast ? "Mark anyone who came late or was absent." : "Tap someone to change or remove them, or an open slot to fill it." }}
        </p>
        <div class="grid gap-4 md:grid-cols-2">
          <div v-for="svc in day.services" :key="svc.key">
            <p class="text-[11px] font-bold uppercase tracking-[0.14em]" :class="svc.service === 'Morning' ? 'text-rose-700' : 'text-stone-600'">{{ svc.service }} · {{ fmtTime(svc.time) }}</p>
            <ul class="mt-2 space-y-1.5">
              <li v-for="sl in svc.slots" :key="sl.role + sl.slot_no">
                <div
                  class="flex items-center gap-2.5 rounded-2xl p-2 pr-3 ring-1 transition"
                  :class="[
                    sl.member ? 'bg-stone-50/80 ring-stone-100' : 'bg-rose-50/40 ring-transparent border-2 border-dashed border-rose-200',
                    canChange(sl) ? 'cursor-pointer hover:bg-white hover:shadow-sm hover:ring-rose-200' : '',
                  ]"
                  :role="canChange(sl) ? 'button' : undefined"
                  :tabindex="canChange(sl) ? 0 : undefined"
                  @click="open(svc, sl)"
                  @keydown.enter="open(svc, sl)"
                >
                  <MusicAvatar v-if="sl.member" :id="sl.member" :name="sl.member_name" :size="30" />
                  <span v-else class="flex h-[30px] w-[30px] shrink-0 items-center justify-center rounded-full border-2 border-dashed border-rose-300 text-rose-400">+</span>
                  <span class="min-w-0 flex-1">
                    <span class="block text-[10px] font-bold uppercase tracking-wide text-stone-500">{{ sl.label }}</span>
                    <span class="flex items-center gap-1.5 truncate text-sm font-semibold" :class="sl.member ? 'text-stone-900' : 'text-rose-700'">
                      {{ sl.member === session.churchMember ? "You" : sl.member ? sl.member_name : "Open" }}
                      <span v-if="sl.member && day.members[sl.member]?.away && !isPast" class="text-[10px] font-bold text-rose-700">· away</span>
                      <span v-else-if="sl.member && day.members[sl.member]?.needs_rest && !isPast" class="h-1.5 w-1.5 rounded-full bg-amber-500" title="Needs rest" />
                    </span>
                  </span>
                  <template v-if="isPast">
                    <span v-if="sl.member && sl.member !== session.churchMember" class="flex shrink-0 gap-0.5 rounded-xl bg-white p-0.5 ring-1 ring-stone-200" @click.stop>
                      <button
                        v-for="a in ATTEND" :key="a.id"
                        class="rounded-lg px-2 py-1 text-[11px] font-bold transition disabled:opacity-50"
                        :class="sl.attendance === a.id ? a.on : a.off"
                        :aria-pressed="sl.attendance === a.id"
                        :disabled="busy === svc.key + sl.role + sl.slot_no"
                        @click="attend(svc, sl, a.id)"
                      >{{ a.label }}</button>
                    </span>
                  </template>
                  <template v-else>
                    <SlotStatus v-if="sl.member" :status="sl.status" size="xs" />
                    <span v-if="canChange(sl)" class="text-xs font-bold text-rose-700">{{ sl.member ? "Change" : "Assign" }}</span>
                  </template>
                </div>
              </li>
            </ul>
          </div>
        </div>
        <p v-if="!isPast && !session.isLeader" class="mt-4 text-xs text-stone-500">Only a Music Team Leader can change who leads worship.</p>
      </div>

      <!-- Songs -->
      <div v-show="current === 'songs'">
        <div class="rounded-2xl bg-stone-50/70 p-3 ring-1 ring-stone-100">
          <SetlistEditor :service-date="date" v-model:setlist="setlist" />
        </div>
        <p class="mt-2 flex items-center gap-1.5 text-[12px] text-stone-500">
          <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0" /></svg>
          Changes save as you go and notify everyone on this Sunday's lineup (one alert, kept up to date). Both services share this set.
        </p>
      </div>

      <!-- Practice & notes -->
      <div v-show="current === 'practice'" class="space-y-3">
        <div class="grid gap-3 sm:grid-cols-2">
          <label class="block">
            <span class="mb-1 block text-xs font-semibold text-stone-600">Practice</span>
            <input v-model="form.practice" type="datetime-local" class="cm-field" @input="dirty = true" />
          </label>
          <label class="block">
            <span class="mb-1 block text-xs font-semibold text-stone-600">Where</span>
            <input v-model="form.location" class="cm-field" placeholder="Church" @input="dirty = true" />
          </label>
        </div>
        <label class="block">
          <span class="mb-1 block text-xs font-semibold text-stone-600">Notes for the team</span>
          <textarea v-model="form.notes" rows="3" class="cm-field h-auto py-2.5" placeholder="Dress code, flow, anything to prepare…" @input="dirty = true" />
        </label>
        <label v-if="form.legacy" class="block">
          <span class="mb-1 block text-xs font-semibold text-stone-600">Other song notes (not in the library)</span>
          <textarea v-model="form.legacy" rows="2" class="cm-field h-auto py-2.5" @input="dirty = true" />
        </label>
        <p class="text-[12px] text-stone-500">Saving tells everyone on this Sunday's lineup what changed.</p>
      </div>
    </template>

    <template v-if="current === 'practice'" #footer>
      <span v-if="dirty" class="mr-auto text-xs font-semibold text-amber-700">Unsaved changes</span>
      <button
        class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
        :disabled="saving || !dirty"
        @click="savePlan"
      >
        <span v-if="saving" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        Save & notify
      </button>
    </template>
  </MusicSheet>

  <AssignSheet v-if="assigning" :item="assigning" @close="assigning = null" @done="load(); emit('changed')" />
</template>
