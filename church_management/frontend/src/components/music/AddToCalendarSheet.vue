<script setup>
/** Put accepted slots (and their practices) in the member's own phone calendar. */
import { computed } from "vue";
import { toast } from "@/composables/useMusicToasts";
import { calendarEvents, downloadIcs, droppedPractices, eventChange, fmtEventTime, googleCalendarUrl, isAndroid, savedEvent } from "@/utils/phoneCalendar";
import MusicSheet from "@/components/music/MusicSheet.vue";

const props = defineProps({
  services: { type: Array, required: true },
  saved: { type: Object, default: null }, // what the member added before
});
const emit = defineEmits(["close", "added"]); // added(events, ids no longer planned)

const events = computed(() => calendarEvents(props.services));
const markOf = (e) => (!savedEvent(e, props.saved) ? null : eventChange(e, props.saved) ? "Changed" : "Added");
const android = isAndroid();
// Practices called off since they were added: only the member can delete those.
const calledOff = computed(() =>
  droppedPractices(props.services, props.saved).map((id) => ({ id, when: fmtEventTime(new Date(props.saved[id].start)) })),
);
const addedBefore = computed(() => events.value.some(markOf));

function add() {
  downloadIcs(events.value);
  emit("added", events.value, droppedPractices(props.services, props.saved));
  toast({ title: "Calendar file ready", body: "Open it, then save the events to your calendar." });
  emit("close");
}
</script>

<template>
  <MusicSheet
    eyebrow="My calendar"
    title="Add to phone calendar"
    :subtitle="`${events.length} event${events.length === 1 ? '' : 's'} from the slots you accepted`"
    @close="emit('close')"
  >
    <ul class="divide-y divide-stone-100 rounded-2xl border border-stone-200">
      <li v-for="e in events" :key="e.id" class="flex items-center gap-3 py-2 pl-3.5 pr-2">
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-semibold leading-snug text-stone-900">{{ e.title }}</span>
          <span class="block text-[13px] text-stone-500">{{ fmtEventTime(e.start) }}<b
            v-if="markOf(e)" class="font-semibold" :class="markOf(e) === 'Added' ? 'text-emerald-700' : 'text-amber-800'"
          > · {{ markOf(e) }}</b></span>
        </span>
        <a
          :href="googleCalendarUrl(e)" target="_blank" rel="noopener"
          class="inline-flex min-h-[44px] shrink-0 items-center rounded-xl text-sm font-bold"
          :class="!android ? 'px-3 text-rose-700 hover:bg-rose-50'
            : markOf(e) === 'Added' ? 'bg-white px-3 text-stone-600 ring-1 ring-stone-200 hover:bg-stone-50'
            : 'bg-rose-700 px-5 text-white hover:bg-rose-800'"
          :aria-label="`Add ${e.title}, ${fmtEventTime(e.start)}, to Google Calendar`"
          @click="emit('added', [e])"
        >{{ !android ? "Google" : markOf(e) === "Added" ? "Add again" : "Add" }}</a>
      </li>
      <li v-for="p in calledOff" :key="p.id" class="flex items-center gap-3 bg-amber-50 py-2 pl-3.5 pr-2 last:rounded-b-2xl">
        <span class="min-w-0 flex-1">
          <span class="block text-sm font-semibold leading-snug text-amber-900">Practice called off</span>
          <span class="block text-[13px] text-amber-900">{{ p.when }} · delete it from your calendar</span>
        </span>
        <button class="min-h-[44px] shrink-0 rounded-xl px-3 text-sm font-bold text-amber-900 hover:bg-amber-100" @click="emit('added', [], [p.id])">I deleted it</button>
      </li>
    </ul>
    <p v-if="android" class="mt-3 text-[13px] leading-relaxed text-stone-600">
      <b class="font-semibold text-stone-800">Add</b> opens Google Calendar with the details filled in. Tap Save there, then come back for the next one.
    </p>
    <p v-else class="mt-3 text-[13px] leading-relaxed text-stone-600">
      <b class="font-semibold text-stone-800">Add to calendar</b> saves a file. Open it and your calendar app offers to add the events.
      To add one event straight to Google Calendar, tap <b class="font-semibold text-stone-800">Google</b> beside it.
    </p>
    <p class="mt-2 text-[13px] leading-relaxed text-stone-600">
      <template v-if="addedBefore">Some of these were added before. If your calendar keeps the old one too, delete it.</template>
      <template v-else>This is a copy. If anything changes later, you'll see a reminder here to update it.</template>
    </p>
    <template #footer>
      <button v-if="android" class="min-h-[44px] rounded-xl bg-white px-4 text-sm font-semibold text-stone-700 ring-1 ring-stone-200 hover:bg-stone-50" @click="add">
        {{ events.length > 1 ? "Add all at once (downloads a file)" : "Download a file instead" }}
      </button>
      <button v-else class="min-h-[44px] rounded-xl bg-rose-700 px-5 text-sm font-bold text-white hover:bg-rose-800" @click="add">Add to calendar</button>
    </template>
  </MusicSheet>
</template>
