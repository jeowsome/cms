<script setup>
/** Pick which waiting slots to accept (all ticked to start), grouped by Sunday. */
import { computed, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toastError } from "@/composables/useMusicToasts";
import { fmtDate, fmtTime, relDays } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";

const props = defineProps({ services: { type: Array, required: true } }); // waiting service cards
const emit = defineEmits(["close", "done"]);

const picked = ref(new Set(props.services.map((s) => s.row_name)));
const busy = ref(false);

const days = computed(() => {
  const out = [];
  for (const s of props.services) {
    let d = out.find((x) => x.date === s.date);
    if (!d) out.push((d = { date: s.date, items: [] }));
    d.items.push(s);
  }
  return out;
});
const allOn = computed(() => picked.value.size === props.services.length);
const count = computed(() => picked.value.size);

function toggle(s) {
  const next = new Set(picked.value);
  next.has(s.row_name) ? next.delete(s.row_name) : next.add(s.row_name);
  picked.value = next;
}
function toggleDay(d) {
  const next = new Set(picked.value);
  const on = d.items.every((s) => next.has(s.row_name));
  d.items.forEach((s) => (on ? next.delete(s.row_name) : next.add(s.row_name)));
  picked.value = next;
}
function toggleAll() {
  picked.value = allOn.value ? new Set() : new Set(props.services.map((s) => s.row_name));
}
const dayOn = (d) => d.items.every((s) => picked.value.has(s.row_name));

async function accept() {
  const chosen = props.services.filter((s) => picked.value.has(s.row_name));
  busy.value = true;
  try {
    const rows = chosen.flatMap((s) => [s.row_name, ...(s.extras || []).map((x) => x.row_name)]);
    await call("church_management.api.music_schedule.confirm_slots", { row_names: JSON.stringify(rows) });
    emit("done", chosen);
    emit("close");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <MusicSheet eyebrow="RSVP" title="Which slots can you serve?" subtitle="Untick any Sunday you're not sure about yet — you can answer it later." @close="emit('close')">
    <button class="mb-2 flex w-full items-center justify-between rounded-xl px-1 py-1.5 text-sm font-semibold text-stone-700" @click="toggleAll">
      <span>{{ allOn ? "Unselect all" : "Select all" }}</span>
      <span class="text-xs text-stone-500">{{ count }} of {{ services.length }} selected</span>
    </button>
    <ul class="space-y-2">
      <li v-for="d in days" :key="d.date" class="overflow-hidden rounded-2xl ring-1 ring-[#E7E2D8]">
        <button class="flex min-h-[44px] w-full items-center gap-3 bg-[#F7F5F0] px-3 text-left" :aria-pressed="dayOn(d)" @click="toggleDay(d)">
          <span class="flex h-5 w-5 shrink-0 items-center justify-center rounded-md ring-2" :class="dayOn(d) ? 'bg-[#0E9F6E] ring-[#0E9F6E]' : 'bg-white ring-stone-300'">
            <svg v-if="dayOn(d)" class="h-3 w-3 text-white" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
          </span>
          <span class="flex-1 text-sm font-bold text-stone-900">{{ fmtDate(d.date, { weekday: "long", month: "long", day: "numeric" }) }}</span>
          <span class="text-xs font-medium text-stone-500">{{ relDays(d.date) }}</span>
        </button>
        <button
          v-for="s in d.items" :key="s.row_name"
          class="flex min-h-[44px] w-full items-center gap-3 border-t border-[#E7E2D8] bg-white px-3 pl-11 text-left"
          :aria-pressed="picked.has(s.row_name)"
          @click="toggle(s)"
        >
          <span class="flex h-4 w-4 shrink-0 items-center justify-center rounded ring-2" :class="picked.has(s.row_name) ? 'bg-[#0E9F6E] ring-[#0E9F6E]' : 'ring-stone-300'">
            <svg v-if="picked.has(s.row_name)" class="h-2.5 w-2.5 text-white" fill="none" stroke="currentColor" stroke-width="3.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
          </span>
          <span class="flex-1 text-sm text-stone-700">{{ s.service }} · {{ fmtTime(s.time) }}</span>
          <span class="text-xs font-semibold text-[#A91038]">{{ s.role_label || s.role }}<template v-for="x in s.extras || []" :key="x.row_name"> + {{ x.role }}</template></span>
        </button>
      </li>
    </ul>
    <template #footer>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="emit('close')">Cancel</button>
      <button
        class="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-[#0E9F6E] px-4 text-sm font-bold text-white shadow-sm hover:brightness-95 disabled:opacity-50"
        :disabled="!count || busy"
        @click="accept"
      >
        <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        Accept {{ count }} slot{{ count === 1 ? "" : "s" }}
      </button>
    </template>
  </MusicSheet>
</template>
