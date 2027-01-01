<script setup>
/**
 * Manage one Sunday: both lineups, the songs, and practice & notes, in tabs.
 * Open to whoever leads worship that day (morning or evening), Music Team
 * Leaders and the Administrator. Songs, practice and notes belong to one
 * service: a worship leader changes only the service they lead. They save only
 * when the leader presses Save, which asks whether to notify that lineup.
 */
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { useUnsaved } from "@/utils/unsaved";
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
  service: { type: String, default: "" }, // Morning | Evening: whose songs and practice open first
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
const service = ref(props.service);
const plans = computed(() => (day.value?.services || []).filter((s) => s.can_edit !== false));
const plan = computed(() => plans.value.find((s) => s.service === service.value) || plans.value[0] || null);
const form = ref({ practice: "", location: "", notes: "", legacy: "" });
const dirty = ref(false);
const editor = ref(null); // SetlistEditor (exposes save / discard)
const songsDirty = ref(false);
const confirming = ref(false); // the "notify the lineup?" step in the footer

async function load(resetForm = false) {
  try {
    day.value = await call(API + "get_day", { sunday_date: props.date });
    if (resetForm || !dirty.value) fillForm();
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(() => load(true));
function fillForm() {
  const p = plan.value || {};
  form.value = {
    practice: (p.practice_datetime || "").replace(" ", "T").slice(0, 16),
    location: p.practice_location || "",
    notes: p.worship_leader_notes || "",
    legacy: p.songs_text || "",
  };
  dirty.value = false;
}
function switchService(name) {
  if (name === plan.value?.service) return;
  if (unsaved.value && !window.confirm(`You have unsaved changes for the ${lineupName.value}. Discard them?`)) return;
  songsDirty.value = false; // the other service opens in a fresh editor
  confirming.value = false;
  service.value = name;
  fillForm();
}
const lineupName = computed(() => `${(plan.value?.service || "").toLowerCase()} service`);

const isPast = computed(() => day.value?.services?.[0]?.is_past);
const TABS = computed(() => [
  { id: "lineup", label: isPast.value ? "Attendance" : "Lineup" },
  { id: "songs", label: "Songs" },
  { id: "practice", label: "Practice & notes" },
]);

// Lineup
// A worship leader edits only the service they lead (svc.can_edit); leaders edit both.
const canEdit = (svc) => svc.can_edit !== false;
const canChange = (sl, svc) => !isPast.value && canEdit(svc) && (sl.role !== "Worship Lead" || session.isLeader) && sl.member !== session.churchMember;
function open(svc, sl) {
  if (!canChange(sl, svc)) return;
  assigning.value = { date: svc.date, service: svc.service, time: svc.time, role: sl.role, slot_no: sl.slot_no, label: sl.label, member: sl.member, guest: sl.guest, led_by: svc.led_by };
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
async function savePlan(notify) {
  saving.value = true;
  const d = parseISO(props.date);
  try {
    const r = await call("church_management.api.music_team.set_worship_plan", {
      month: MONTHS[d.getMonth()],
      year: d.getFullYear(),
      sunday_date: props.date,
      service_time: plan.value.service,
      songs: form.value.legacy,
      practice_datetime: form.value.practice ? form.value.practice.replace("T", " ") + ":00" : "",
      practice_location: form.value.location,
      worship_leader_notes: form.value.notes,
      notify: notify ? 1 : 0,
    });
    dirty.value = false;
    confirming.value = false;
    toast({ title: "Saved", body: savedBody(notify, r.notified) });
    await load(); // so switching services shows what was saved
    emit("changed");
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}
function savedBody(notify, n) {
  if (!notify) return "The team wasn't notified.";
  return n ? `${n} ${n === 1 ? "person" : "people"} in the ${lineupName.value} notified.` : "Nobody else on that lineup has a login to notify.";
}
async function saveSongs(notify) {
  saving.value = true;
  try {
    const n = await editor.value.save(notify);
    confirming.value = false;
    toast({ title: "Songs saved", body: savedBody(notify, n) });
    emit("changed");
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}
const unsaved = computed(() => (current.value === "songs" ? songsDirty.value : current.value === "practice" ? dirty.value : false));
function switchTab(id) {
  if (id === current.value) return;
  if (unsaved.value && !window.confirm("You have unsaved changes on this tab. Discard them?")) return;
  if (current.value === "songs" && songsDirty.value) editor.value?.discard();
  if (current.value === "practice" && dirty.value) fillForm();
  confirming.value = false;
  current.value = id;
}
// Leaving the page (the setlist's Practice ▸ or a song title, back button,
// closing the tab) with unsaved songs or practice asks first.
const anyUnsaved = () => songsDirty.value || dirty.value;
useUnsaved(anyUnsaved);
onBeforeRouteLeave(() => !anyUnsaved() || window.confirm("You have unsaved changes in Manage Sunday. Leave without saving?"));
const onUnload = (e) => {
  if (!anyUnsaved()) return;
  e.preventDefault();
  e.returnValue = "";
};
window.addEventListener("beforeunload", onUnload);
onBeforeUnmount(() => window.removeEventListener("beforeunload", onUnload));

function close() {
  if ((songsDirty.value || dirty.value) && !window.confirm("You have unsaved changes. Close without saving?")) return;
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
        @click="switchTab(t.id)"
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
            <p class="text-[11px] font-bold uppercase tracking-[0.14em]" :class="svc.service === 'Morning' ? 'text-rose-700' : 'text-stone-600'">
              {{ svc.service }} · {{ fmtTime(svc.time) }}
              <span v-if="!canEdit(svc)" class="ml-1 normal-case tracking-normal font-semibold text-stone-500">· view only (led by someone else)</span>
            </p>
            <ul class="mt-2 space-y-1.5">
              <li v-for="sl in svc.slots" :key="sl.role + sl.slot_no">
                <div
                  class="flex items-center gap-2.5 rounded-2xl p-2 pr-3 ring-1 transition"
                  :class="[
                    sl.member || sl.guest || svc.led_by ? 'bg-stone-50/80 ring-stone-100' : 'bg-rose-50/40 ring-transparent border-2 border-dashed border-rose-200',
                    canChange(sl, svc) ? 'cursor-pointer hover:bg-white hover:shadow-sm hover:ring-rose-200' : '',
                  ]"
                  :role="canChange(sl, svc) ? 'button' : undefined"
                  :tabindex="canChange(sl, svc) ? 0 : undefined"
                  @click="open(svc, sl)"
                  @keydown.enter="open(svc, sl)"
                >
                  <MusicAvatar v-if="sl.member" :id="sl.member" :name="sl.member_name" :src="sl.image || ''" :size="30" />
                  <span v-else class="flex h-[30px] w-[30px] shrink-0 items-center justify-center rounded-full border-2 border-dashed border-rose-300 text-rose-400">+</span>
                  <span class="min-w-0 flex-1">
                    <span class="block text-[10px] font-bold uppercase tracking-wide text-stone-500">{{ sl.label }}</span>
                    <span class="flex items-center gap-1.5 truncate text-sm font-semibold" :class="sl.member || sl.guest ? 'text-stone-900' : svc.led_by ? 'text-stone-500' : 'text-rose-700'">
                      {{ sl.member === session.churchMember ? "You" : sl.member ? sl.member_name : sl.guest || svc.led_by || "Open" }}
                      <span v-if="sl.member && day.members[sl.member]?.away && !isPast" class="text-[10px] font-bold text-rose-700">· away</span>
                      <span v-else-if="sl.member && day.members[sl.member]?.needs_rest && !isPast" class="h-1.5 w-1.5 rounded-full bg-amber-500" title="Needs rest" />
                    </span>
                  </span>
                  <template v-if="isPast">
                    <span v-if="sl.member && sl.member !== session.churchMember && canEdit(svc)" class="flex shrink-0 gap-0.5 rounded-xl bg-white p-0.5 ring-1 ring-stone-200" @click.stop>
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
                    <span v-if="canChange(sl, svc)" class="text-xs font-bold text-rose-700">{{ sl.member || sl.guest ? "Change" : svc.led_by ? "Add name" : "Assign" }}</span>
                  </template>
                </div>
              </li>
            </ul>
          </div>
        </div>
        <p v-if="!isPast && !session.isLeader" class="mt-4 text-xs text-stone-500">Only a Music Team Leader can change who leads worship.</p>
      </div>

      <!-- Songs and practice belong to one service -->
      <div v-if="current !== 'lineup' && plan" class="mb-3">
        <div v-if="plans.length > 1" class="grid grid-cols-2 gap-1 rounded-2xl bg-stone-100 p-1" role="radiogroup" aria-label="Service">
          <button
            v-for="p in plans" :key="p.service" role="radio"
            :aria-checked="p.service === plan.service"
            class="min-h-[40px] rounded-xl px-3 text-sm font-semibold transition"
            :class="p.service === plan.service ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-600 hover:text-stone-900'"
            @click="switchService(p.service)"
          >{{ p.service }} · {{ fmtTime(p.time) }}</button>
        </div>
        <p v-else class="text-sm font-semibold text-stone-800">{{ plan.service }} service · {{ fmtTime(plan.time) }}</p>
      </div>

      <!-- Songs -->
      <div v-show="current === 'songs'">
        <div class="rounded-2xl bg-stone-50/70 p-3 ring-1 ring-stone-100">
          <SetlistEditor v-if="plan" :key="plan.service" ref="editor" :service-date="date" :service="plan.service" v-model:setlist="plan.setlist" @dirty="(v) => { songsDirty = v; if (!v) confirming = false; }" />
        </div>
        <p class="mt-2 flex items-center gap-1.5 text-[12px] text-stone-500">
          <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14.857 17.082a23.848 23.848 0 0 0 5.454-1.31A8.967 8.967 0 0 1 18 9.75V9A6 6 0 0 0 6 9v.75a8.967 8.967 0 0 1-2.312 6.022c1.733.64 3.56 1.085 5.455 1.31m5.714 0a24.255 24.255 0 0 1-5.714 0m5.714 0a3 3 0 1 1-5.714 0" /></svg>
          Nothing is sent until you press Save. You can then choose whether to notify the lineup. These songs are for the {{ lineupName }} only.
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
        <p class="text-[12px] text-stone-500">Nothing is sent until you press Save. You can then choose whether to notify the lineup. This is for the {{ lineupName }} only.</p>
      </div>
    </template>

    <template v-if="current === 'songs' || current === 'practice'" #footer>
      <!-- Step 2: confirm, and choose whether the lineup hears about it -->
      <template v-if="confirming">
        <p class="mr-auto text-sm font-semibold text-stone-800">Notify everyone in the {{ lineupName }} about the {{ current === "songs" ? "songs" : "practice and notes" }}?</p>
        <button class="rounded-xl px-3 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" :disabled="saving" @click="confirming = false">Back</button>
        <button
          class="rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50 disabled:opacity-50"
          :disabled="saving"
          @click="current === 'songs' ? saveSongs(false) : savePlan(false)"
        >Save only</button>
        <button
          class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
          :disabled="saving"
          @click="current === 'songs' ? saveSongs(true) : savePlan(true)"
        >
          <span v-if="saving" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
          Save &amp; notify
        </button>
      </template>
      <!-- Step 1 -->
      <template v-else>
        <span v-if="unsaved" class="mr-auto text-xs font-semibold text-amber-700">Unsaved changes</span>
        <button
          class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
          :disabled="saving || !unsaved"
          @click="confirming = true"
        >Save…</button>
      </template>
    </template>
  </MusicSheet>

  <AssignSheet v-if="assigning" :item="assigning" @close="assigning = null" @done="load(); emit('changed')" />
</template>
