<script setup>
/** Pick one or more songs from the library (used by the setlist editor). */
import { computed, onMounted, ref } from "vue";
import { useSongsStore } from "@/stores/songs";
import { tagClass } from "@/utils/songTags";
import { SONG_SORTS, groupSongs, playedText } from "@/utils/songSort";

const props = defineProps({
  exclude: { type: Array, default: () => [] }, // song names already chosen
});
const emit = defineEmits(["close", "pick"]);
const store = useSongsStore();

const search = ref("");
const language = ref("All");
const tag = ref("");
const sort = ref("title");
const picked = ref([]);

onMounted(() => store.load().catch(() => {}));

const usedTags = computed(() => {
  const used = new Set(store.songs.flatMap((s) => s.tags));
  return store.tags.filter((t) => used.has(t.name));
});

const list = computed(() => {
  const found = store.songs.filter(
    (s) =>
      (language.value === "All" || s.language === language.value) &&
      (!tag.value || s.tags.includes(tag.value)) &&
      store.matches(s, search.value.trim())
  );
  return groupSongs(found, store.plays, sort.value).flatMap((g) => g.songs);
});

function toggle(name) {
  if (props.exclude.includes(name)) return;
  picked.value = picked.value.includes(name) ? picked.value.filter((n) => n !== name) : [...picked.value, name];
}

function done() {
  const byName = Object.fromEntries(store.songs.map((s) => [s.name, s]));
  emit("pick", picked.value.map((n) => byName[n]).filter(Boolean));
}
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-end md:items-center justify-center md:p-4">
    <div class="absolute inset-0 bg-black/40" @click="emit('close')" />
    <div class="relative bg-white w-full md:max-w-lg rounded-t-2xl md:rounded-2xl shadow-2xl overflow-hidden h-[85vh] md:h-[75vh] flex flex-col">
      <div class="px-5 py-3 border-b border-ink-100 flex items-center justify-between">
        <div class="text-[10px] font-black uppercase tracking-widest text-rose-700">Add songs</div>
        <button class="text-ink-400 hover:text-ink-700" aria-label="Close" @click="emit('close')">✕</button>
      </div>
      <div class="px-5 py-3 border-b border-ink-100 space-y-2">
        <input v-model="search" type="search" placeholder="Search songs…" autofocus
               class="w-full px-3 py-2 bg-ink-50 border border-ink-200 rounded-lg text-sm focus:bg-white focus:border-rose-500 outline-none" />
        <label class="flex items-center gap-2 text-[11px] font-bold text-ink-500">
          Sort
          <select v-model="sort" class="min-h-[36px] flex-1 rounded-lg border border-ink-200 bg-white px-2 text-sm font-semibold text-ink-900 outline-none focus:border-rose-500">
            <option v-for="o in SONG_SORTS" :key="o.id" :value="o.id">{{ o.label }}</option>
          </select>
        </label>
        <div class="flex items-center gap-1.5 overflow-x-auto pb-0.5">
          <div class="flex rounded-lg bg-ink-100 p-0.5 shrink-0">
            <button v-for="l in ['All', 'English', 'Filipino']" :key="l"
                    class="px-2.5 py-1 text-[11px] font-bold rounded-md"
                    :class="language === l ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'"
                    @click="language = l">{{ l }}</button>
          </div>
          <button v-for="t in usedTags" :key="t.name"
                  class="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold"
                  :class="tag === t.name ? 'bg-ink-900 text-white' : tagClass(t.color)"
                  @click="tag = tag === t.name ? '' : t.name">{{ t.name }}</button>
        </div>
      </div>
      <div class="flex-1 overflow-y-auto divide-y divide-ink-100">
        <div v-if="store.loading && !store.loaded" class="px-5 py-8 text-center text-xs text-ink-400">Loading…</div>
        <div v-else-if="!list.length" class="px-5 py-8 text-center text-xs text-ink-400">No songs match.</div>
        <button
          v-for="s in list" :key="s.name"
          class="w-full px-5 py-2.5 flex items-center gap-3 text-left hover:bg-rose-50 disabled:opacity-40 disabled:hover:bg-white"
          :disabled="exclude.includes(s.name)"
          @click="toggle(s.name)"
        >
          <span class="w-5 h-5 rounded-md ring-1 flex items-center justify-center text-[11px] shrink-0"
                :class="picked.includes(s.name) ? 'bg-rose-600 ring-rose-600 text-white' : 'ring-ink-300'">{{ picked.includes(s.name) ? "✓" : "" }}</span>
          <span class="min-w-0 flex-1">
            <span class="block text-sm font-semibold text-ink-900 truncate">{{ s.title }}</span>
            <span class="block text-[11px] text-ink-500 truncate">{{ s.language }}<template v-if="s.tags.length"> · {{ s.tags.join(", ") }}</template><template v-if="exclude.includes(s.name)"> · already in setlist</template></span>
            <span v-if="store.plays[s.name]" class="block text-[11px] text-ink-500 truncate">{{ playedText(store.plays[s.name]) }}</span>
          </span>
          <span class="text-[11px] font-bold text-rose-700">{{ s.song_key }}</span>
        </button>
      </div>
      <div class="px-5 py-3 border-t border-ink-100 flex items-center justify-between">
        <span class="text-[11px] text-ink-500">{{ picked.length }} selected</span>
        <button class="px-4 py-2 text-xs font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700 disabled:bg-ink-300" :disabled="!picked.length" @click="done">
          Add {{ picked.length || "" }} {{ picked.length === 1 ? "song" : "songs" }}
        </button>
      </div>
    </div>
  </div>
</template>
