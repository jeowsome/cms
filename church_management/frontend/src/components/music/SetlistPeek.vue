<script setup>
/**
 * A service's songs from the library: order, section, key. Each opens practice
 * mode. With `reorder`, its worship leader (or a Music Team Leader) can put the
 * songs in a new order right here.
 */
import { computed, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";

const props = defineProps({
  setlist: { type: Object, default: null },
  songsText: { type: String, default: "" },
  compact: { type: Boolean, default: false },
  canAdd: { type: Boolean, default: false }, // the viewer leads that Sunday
  reorder: { type: Object, default: null }, // { date, service } when the viewer may change the order
});
const emit = defineEmits(["add", "reordered"]);

const items = computed(() => props.setlist?.items || []);
const legacy = computed(() => (props.songsText || "").split("\n").map((s) => s.trim()).filter(Boolean));
const href = (i) => ({ path: `/music/setlist/${encodeURIComponent(props.setlist.name)}`, query: { i } });

const draft = ref(null); // the songs in their new order while reordering
const saving = ref(false);
const changed = computed(() => !!draft.value?.some((it, i) => it !== draft.value.start[i]));
function start() {
  const list = items.value.map((it, i) => ({ ...it, row: i })); // the same song may be in twice
  list.start = [...list];
  draft.value = list;
}
function move(i, by) {
  const list = [...draft.value];
  list.start = draft.value.start;
  [list[i], list[i + by]] = [list[i + by], list[i]];
  draft.value = list;
}
async function save(notify) {
  saving.value = true;
  try {
    const r = await call("church_management.api.songs.reorder_setlist", {
      service_date: props.reorder.date,
      service_time: props.reorder.service,
      songs: JSON.stringify(draft.value.map((it) => it.song)),
      notify: notify ? 1 : 0,
    });
    draft.value = null;
    emit("reordered", r);
    toast({ title: "Song order saved", body: notify ? `${r.notified} in the ${props.reorder.service.toLowerCase()} lineup notified.` : "The team wasn't notified." });
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div>
    <template v-if="draft">
      <p class="mb-2 text-[13px] text-stone-600">Use the arrows to put the {{ reorder.service.toLowerCase() }} songs in order.</p>
      <TransitionGroup tag="ol" name="reorder" class="relative overflow-hidden rounded-2xl bg-white ring-1 ring-rose-200">
        <li v-for="(it, i) in draft" :key="it.row" class="flex items-center gap-2 border-b border-stone-100 bg-white py-1 pl-3 pr-1 last:border-0">
          <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-stone-50 text-xs font-bold text-stone-600 ring-1 ring-stone-200">{{ i + 1 }}</span>
          <span class="min-w-0 flex-1">
            <span v-if="it.section" class="block text-[10px] font-bold uppercase tracking-[0.12em] text-rose-700">{{ it.section }}</span>
            <span class="block truncate text-sm font-semibold text-stone-900">{{ it.title }}</span>
          </span>
          <button
            v-for="a in [{ by: -1, word: 'up', d: 'm4.5 15.75 7.5-7.5 7.5 7.5' }, { by: 1, word: 'down', d: 'm19.5 8.25-7.5 7.5-7.5-7.5' }]" :key="a.word"
            class="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl text-stone-700 hover:bg-rose-50 hover:text-rose-700 disabled:opacity-25"
            :disabled="saving || !draft[i + a.by]"
            :aria-label="`Move ${it.title} ${a.word}`"
            @click="move(i, a.by)"
          >
            <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" :d="a.d" /></svg>
          </button>
        </li>
      </TransitionGroup>
      <div class="mt-2.5 flex flex-wrap items-center justify-end gap-2">
        <button class="min-h-[44px] rounded-xl px-3 text-sm font-semibold text-stone-600 hover:bg-stone-100" :disabled="saving" @click="draft = null">Cancel</button>
        <button class="min-h-[44px] rounded-xl bg-white px-4 text-sm font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50 disabled:opacity-50" :disabled="saving || !changed" @click="save(false)">Save only</button>
        <button class="min-h-[44px] rounded-xl bg-rose-700 px-4 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50" :disabled="saving || !changed" @click="save(true)">Save &amp; notify</button>
      </div>
    </template>
    <ol v-else-if="items.length" class="divide-y divide-stone-100 overflow-hidden rounded-2xl bg-stone-50/80 ring-1 ring-stone-100">
      <li v-for="(it, i) in items" :key="it.song + i">
        <RouterLink :to="href(i)" class="group flex items-center gap-3 px-3 py-2.5 transition hover:bg-white">
          <span class="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white text-xs font-bold text-stone-500 ring-1 ring-stone-200 group-hover:text-rose-700">{{ i + 1 }}</span>
          <span class="min-w-0 flex-1">
            <span v-if="it.section" class="block text-[10px] font-bold uppercase tracking-[0.12em] text-rose-700">{{ it.section }}</span>
            <span class="block truncate text-sm font-semibold text-stone-900">{{ it.title }}</span>
            <span v-if="it.notes && !compact" class="block truncate text-xs text-stone-500">{{ it.notes }}</span>
          </span>
          <span class="shrink-0 rounded-lg bg-white px-2 py-1 font-mono text-xs font-bold text-rose-800 ring-1 ring-rose-100">{{ it.song_key || it.original_key || "—" }}</span>
          <svg class="h-4 w-4 shrink-0 text-stone-300 group-hover:text-rose-600" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m8.25 4.5 7.5 7.5-7.5 7.5" /></svg>
        </RouterLink>
      </li>
    </ol>
    <ul v-if="legacy.length" class="mt-2 space-y-1 text-sm text-stone-700">
      <li v-for="(l, i) in legacy" :key="i" class="flex gap-2"><span class="text-stone-400">•</span>{{ l }}</li>
    </ul>
    <div
      v-if="!items.length && !legacy.length"
      class="flex items-center justify-between gap-3 rounded-2xl border border-dashed border-stone-200 bg-stone-50 px-3 py-2.5"
    >
      <p class="text-[13px] text-stone-500">{{ canAdd ? "No songs picked yet." : "Songs aren't posted yet." }}</p>
      <button
        v-if="canAdd"
        class="inline-flex min-h-[36px] shrink-0 items-center rounded-xl bg-white px-3 text-xs font-bold text-rose-700 ring-1 ring-rose-200 hover:bg-rose-50"
        @click="emit('add')"
      >+ Add songs</button>
    </div>
    <div v-if="items.length && !compact && !draft" class="mt-2 flex flex-wrap items-center gap-2">
    <RouterLink
      :to="`/music/setlist/${encodeURIComponent(setlist.name)}`"
      class="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-stone-900 px-3.5 text-xs font-bold text-white hover:bg-stone-700"
    >
      <svg class="h-3.5 w-3.5" fill="currentColor" viewBox="0 0 24 24"><path d="M8 5.14v13.72a1 1 0 0 0 1.5.86l11-6.86a1 1 0 0 0 0-1.72l-11-6.86A1 1 0 0 0 8 5.14Z" /></svg>
      Practice the set
    </RouterLink>
    <button
      v-if="reorder && items.length > 1"
      class="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-white px-3.5 text-xs font-bold text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50"
      @click="start"
    >
      <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M3 7.5 7.5 3m0 0L12 7.5M7.5 3v13.5m13.5 0L16.5 21m0 0L12 16.5m4.5 4.5V7.5" /></svg>
      Reorder songs
    </button>
    </div>
  </div>
</template>

<style scoped>
.reorder-move { transition: transform 0.18s ease; }
@media (prefers-reduced-motion: reduce) { .reorder-move { transition: none; } }
</style>
