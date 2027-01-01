<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { usePersistedRef } from "@/composables/usePersistedRef";
import { useRealtime } from "@/composables/useRealtime";
import { useSessionStore } from "@/stores/session";
import { useSongsStore } from "@/stores/songs";
import { tagClass } from "@/utils/songTags";
import { SONG_SORTS, groupSongs, playedText } from "@/utils/songSort";
import { fmtDate } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import SongTagsModal from "@/components/songs/SongTagsModal.vue";

const router = useRouter();
const session = useSessionStore();
const store = useSongsStore();

const search = ref("");
const language = usePersistedRef("cm-songs-language", "All");
const sort = usePersistedRef("cm-songs-sort", "title");
const activeSort = computed(() => (SONG_SORTS.some((x) => x.id === sort.value) ? sort.value : "title"));
const tagFilter = ref([]);
const reviewOnly = ref(false);
const lyricHits = ref(new Set());
const showTags = ref(false);
const error = ref("");

onMounted(async () => {
  try {
    await store.load(true);
  } catch (e) {
    error.value = e.message || "Could not load songs.";
  }
});

useRealtime("music_team_event", (msg) => {
  if (["song_saved", "song_deleted", "song_tags_changed", "setlist_updated"].includes(msg.action)) store.load(true);
});

let timer = 0;
watch(search, (q) => {
  clearTimeout(timer);
  q = q.trim();
  if (q.length < 3) {
    lyricHits.value = new Set();
    return;
  }
  timer = setTimeout(async () => {
    try {
      const names = await call(store.API + "search_lyrics", { q });
      if (search.value.trim() === q) lyricHits.value = new Set(names || []);
    } catch {}
  }, 300);
});

const languages = computed(() => {
  const present = new Set(store.songs.map((s) => s.language));
  return ["All", ...["English", "Filipino", "Other"].filter((l) => present.has(l))];
});

// The remembered language may have no songs any more; fall back to All.
const activeLanguage = computed(() => (languages.value.includes(language.value) ? language.value : "All"));

const reviewCount = computed(() => store.songs.filter((s) => s.needs_review).length);

const filtered = computed(() => {
  const q = search.value.trim();
  return store.songs.filter((s) => {
    if (activeLanguage.value !== "All" && s.language !== activeLanguage.value) return false;
    if (reviewOnly.value && !s.needs_review) return false;
    if (tagFilter.value.length && !tagFilter.value.every((t) => s.tags.includes(t))) return false;
    return store.matches(s, q) || lyricHits.value.has(s.name);
  });
});

const groups = computed(() => groupSongs(filtered.value, store.plays, activeSort.value));

function toggleTag(name) {
  tagFilter.value = tagFilter.value.includes(name)
    ? tagFilter.value.filter((t) => t !== name)
    : [...tagFilter.value, name];
}

function clearFilters() {
  search.value = "";
  tagFilter.value = [];
  reviewOnly.value = false;
  language.value = "All";
}

const usedTags = computed(() => {
  const used = new Set(store.songs.flatMap((s) => s.tags));
  return store.tags.filter((t) => used.has(t.name));
});
</script>

<template>
  <div class="bg-[#f0eee9] min-h-full">
    <MusicHeader title="Song Library" :subtitle="`${store.songs.length} songs · chords for keys, guitar and bass`">
      <template v-if="session.isWorshipLeader">
        <button class="px-3 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-50 rounded-lg ring-1 ring-rose-200" @click="router.push('/music/songs/import')">Import PDFs</button>
        <button class="px-3 py-1.5 text-xs font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700" @click="router.push('/music/songs/new')">New song</button>
      </template>
    </MusicHeader>
    <div class="max-w-4xl mx-auto bg-white min-h-screen shadow">

      <!-- Filters -->
      <div class="px-4 sm:px-6 pt-4 pb-3 space-y-3 border-b border-ink-100">
        <div class="relative">
          <svg class="w-4 h-4 text-ink-400 absolute left-3 top-1/2 -translate-y-1/2" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path stroke-linecap="round" d="m20 20-3.5-3.5"/></svg>
          <input
            v-model="search"
            type="search"
            placeholder="Search title, artist or lyrics…"
            class="w-full pl-9 pr-3 py-2.5 bg-ink-50 border border-ink-200 rounded-xl text-sm focus:bg-white focus:border-rose-500 outline-none"
          />
        </div>
        <div class="flex items-center gap-2 overflow-x-auto pb-0.5">
          <div class="flex rounded-lg bg-ink-100 p-0.5 shrink-0">
            <button
              v-for="l in languages" :key="l"
              class="px-3 py-1 text-xs font-bold rounded-md"
              :class="activeLanguage === l ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'"
              @click="language = l"
            >{{ l }}</button>
          </div>
          <button
            v-if="session.isWorshipLeader && reviewCount"
            class="shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold ring-1"
            :class="reviewOnly ? 'bg-amber-500 text-white ring-amber-500' : 'bg-amber-50 text-amber-800 ring-amber-200'"
            @click="reviewOnly = !reviewOnly"
          >Needs review · {{ reviewCount }}</button>
          <button
            v-for="t in usedTags" :key="t.name"
            class="shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold transition"
            :class="tagFilter.includes(t.name) ? 'bg-ink-900 text-white' : tagClass(t.color)"
            @click="toggleTag(t.name)"
          >{{ t.name }}</button>
          <button
            v-if="session.isWorshipLeader"
            class="shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold text-ink-500 border border-dashed border-ink-300 hover:text-rose-700 hover:border-rose-300"
            @click="showTags = true"
          >Manage tags</button>
        </div>
        <div class="-mx-4 flex items-center gap-1.5 overflow-x-auto px-4 py-0.5 scrollbar-hide sm:mx-0 sm:px-0" role="group" aria-label="Sort songs">
          <span class="shrink-0 text-[11px] font-bold text-ink-500">Sort</span>
          <button
            v-for="o in SONG_SORTS" :key="o.id"
            class="min-h-[36px] shrink-0 whitespace-nowrap rounded-full px-3 text-xs font-bold transition"
            :class="activeSort === o.id ? 'bg-rose-700 text-white' : 'bg-white text-ink-700 ring-1 ring-ink-200 hover:ring-ink-300'"
            :aria-pressed="activeSort === o.id"
            @click="sort = o.id"
          >{{ o.label }}</button>
        </div>
      </div>

      <div v-if="error" class="px-6 py-10 text-center text-rose-700 text-sm">{{ error }}</div>
      <div v-else-if="store.loading && !store.loaded" class="px-6 py-10 text-center text-ink-400 text-sm">Loading songs…</div>

      <div v-else-if="!store.songs.length" class="px-6 py-16 text-center">
        <div class="text-4xl mb-3">🎵</div>
        <div class="font-bold text-ink-900">No songs yet</div>
        <p class="text-sm text-ink-500 mt-1 max-w-sm mx-auto">
          <template v-if="session.isWorshipLeader">Import your English and Filipino song PDFs, or add a song by hand.</template>
          <template v-else>The worship leader hasn't added songs yet.</template>
        </p>
        <div v-if="session.isWorshipLeader" class="mt-4 flex justify-center gap-2">
          <button class="px-4 py-2 text-sm font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700" @click="router.push('/music/songs/import')">Import PDFs</button>
          <button class="px-4 py-2 text-sm font-bold text-ink-700 rounded-lg ring-1 ring-ink-200 hover:bg-ink-50" @click="router.push('/music/songs/new')">New song</button>
        </div>
      </div>

      <div v-else-if="!filtered.length" class="px-6 py-12 text-center text-sm text-ink-500">
        No songs match.
        <button class="text-rose-700 font-semibold hover:underline" @click="clearFilters">Clear filters</button>
      </div>

      <div v-else class="pb-10">
        <div class="px-4 sm:px-6 py-2 text-[11px] text-ink-500">{{ filtered.length }} of {{ store.songs.length }} songs<template v-if="activeSort !== 'title' && activeSort !== 'new' && store.playsSince"> · counted from the setlists, since {{ fmtDate(store.playsSince, { month: "short", day: "numeric", year: "numeric" }) }}</template></div>
        <section v-for="g in groups" :key="g.label">
          <div class="px-4 sm:px-6 py-1 bg-ink-50 text-[10px] font-black uppercase tracking-widest text-ink-500 border-y border-ink-100">{{ g.label }}</div>
          <RouterLink
            v-for="s in g.songs" :key="s.name"
            :to="`/music/songs/${encodeURIComponent(s.name)}`"
            class="flex items-center gap-3 px-4 sm:px-6 py-3 border-b border-ink-100 hover:bg-rose-50/50 transition"
          >
            <div class="w-10 h-10 rounded-xl flex items-center justify-center text-xs font-black shrink-0"
                 :class="s.song_key ? 'bg-rose-50 text-rose-700 ring-1 ring-rose-100' : 'bg-ink-50 text-ink-300'">
              {{ s.song_key || "—" }}
            </div>
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2">
                <span class="font-bold text-sm text-ink-900 truncate">{{ s.title }}</span>
                <span v-if="s.needs_review && session.isWorshipLeader" class="w-2 h-2 rounded-full bg-amber-400 shrink-0" title="Needs review" />
              </div>
              <div class="text-[11px] text-ink-500 truncate">
                {{ s.language }}<span v-if="s.artist"> · {{ s.artist }}</span><span v-if="!s.has_chords" class="text-ink-400"> · lyrics only</span>
                <span v-if="lyricHits.has(s.name) && !store.matches(s, search.trim())" class="text-rose-600"> · lyrics match</span>
              </div>
              <div v-if="store.plays[s.name]" class="text-[11px] text-ink-500 truncate">{{ playedText(store.plays[s.name]) }}</div>
            </div>
            <div class="hidden sm:flex flex-wrap justify-end gap-1 max-w-[45%]">
              <span v-for="t in s.tags" :key="t" class="px-2 py-0.5 rounded-full text-[10px] font-bold" :class="tagClass(store.tagColor[t])">{{ t }}</span>
            </div>
            <svg class="w-4 h-4 text-ink-300 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="m9 5 7 7-7 7"/></svg>
          </RouterLink>
        </section>
      </div>
    </div>

    <SongTagsModal v-if="showTags" @close="showTags = false" @changed="store.load(true)" />
  </div>
</template>
