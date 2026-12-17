<script setup>
/** A service's songs from the library: order, section, key — each opens practice mode. */
import { computed } from "vue";

const props = defineProps({
  setlist: { type: Object, default: null },
  songsText: { type: String, default: "" },
  compact: { type: Boolean, default: false },
  canAdd: { type: Boolean, default: false }, // the viewer leads that Sunday
});
const emit = defineEmits(["add"]);

const items = computed(() => props.setlist?.items || []);
const legacy = computed(() => (props.songsText || "").split("\n").map((s) => s.trim()).filter(Boolean));
const href = (i) => ({ path: `/music/setlist/${encodeURIComponent(props.setlist.name)}`, query: { i } });
</script>

<template>
  <div>
    <ol v-if="items.length" class="divide-y divide-stone-100 overflow-hidden rounded-2xl bg-stone-50/80 ring-1 ring-stone-100">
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
    <RouterLink
      v-if="items.length && !compact"
      :to="`/music/setlist/${encodeURIComponent(setlist.name)}`"
      class="mt-2 inline-flex items-center gap-1.5 rounded-xl bg-stone-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-stone-700"
    >
      <svg class="h-3.5 w-3.5" fill="currentColor" viewBox="0 0 24 24"><path d="M8 5.14v13.72a1 1 0 0 0 1.5.86l11-6.86a1 1 0 0 0 0-1.72l-11-6.86A1 1 0 0 0 8 5.14Z" /></svg>
      Practice the set
    </RouterLink>
  </div>
</template>
