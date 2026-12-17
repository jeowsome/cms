<script setup>
/** Worship leader: songs (from the library), practice time and notes for one Sunday. */
import { ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtLongDate, MONTHS, parseISO } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";
import SetlistEditor from "@/components/songs/SetlistEditor.vue";

const props = defineProps({ day: { type: Object, required: true } }); // a board service (any of the date's two)
const emit = defineEmits(["close", "done"]);

const setlist = ref(props.day.setlist);
const practice = ref((props.day.practice_datetime || "").replace(" ", "T").slice(0, 16));
const location = ref(props.day.practice_location || "");
const notes = ref(props.day.worship_leader_notes || "");
const legacy = ref(props.day.songs_text || "");
const busy = ref(false);

async function save() {
  busy.value = true;
  const d = parseISO(props.day.date);
  try {
    await call("church_management.api.music_team.set_worship_plan", {
      month: MONTHS[d.getMonth()],
      year: d.getFullYear(),
      sunday_date: props.day.date,
      songs: legacy.value,
      practice_datetime: practice.value ? practice.value.replace("T", " ") + ":00" : "",
      practice_location: location.value,
      worship_leader_notes: notes.value,
    });
    toast({ title: "Plan saved", body: "The team sees it on their schedule." });
    emit("done");
    emit("close");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <MusicSheet eyebrow="Worship plan" :title="fmtLongDate(day.date)" :subtitle="[day.theme, day.sermon_title].filter(Boolean).join(' · ')" size="lg" @close="emit('close')">
    <div class="rounded-2xl bg-stone-50/70 p-3 ring-1 ring-stone-100">
      <SetlistEditor :service-date="day.date" v-model:setlist="setlist" />
      <p class="mt-2 text-[11px] text-stone-500">Songs save as you go. Both services that Sunday share this set.</p>
    </div>

    <div v-if="legacy" class="mt-4">
      <label class="mb-1 block text-xs font-semibold text-stone-600">Other song notes (not in the library)</label>
      <textarea v-model="legacy" rows="2" class="cm-field h-auto py-2.5" />
    </div>

    <div class="mt-4 grid gap-3 sm:grid-cols-2">
      <label class="block">
        <span class="mb-1 block text-xs font-semibold text-stone-600">Practice</span>
        <input v-model="practice" type="datetime-local" class="cm-field" />
      </label>
      <label class="block">
        <span class="mb-1 block text-xs font-semibold text-stone-600">Where</span>
        <input v-model="location" class="cm-field" placeholder="Sanctuary" />
      </label>
    </div>
    <label class="mt-3 block">
      <span class="mb-1 block text-xs font-semibold text-stone-600">Notes for the team</span>
      <textarea v-model="notes" rows="3" class="cm-field h-auto py-2.5" placeholder="Dress code, flow, anything to prepare…" />
    </label>

    <template #footer>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="emit('close')">Close</button>
      <button
        class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
        :disabled="busy"
        @click="save"
      >
        <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        Save practice & notes
      </button>
    </template>
  </MusicSheet>
</template>
