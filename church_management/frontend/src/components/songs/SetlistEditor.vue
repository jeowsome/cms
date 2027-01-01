<script setup>
/**
 * Worship Leader's setlist for one service (a date, morning or evening): songs from the library in
 * order, each with the key for that service. Changes stay here until the
 * parent calls save() (exposed), so the team is told once, when the leader
 * confirms, and not on every edit.
 */
import { ref, watch } from "vue";
import { useRouter } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { useSongsStore } from "@/stores/songs";
import { MAJOR_KEYS, MINOR_KEYS, parseKey } from "@/utils/chords";
import SongPickerModal from "@/components/songs/SongPickerModal.vue";
import ShareLink from "@/components/songs/ShareLink.vue";

const props = defineProps({
  serviceDate: { type: String, required: true },
  service: { type: String, required: true }, // Morning | Evening
  setlist: { type: Object, default: null },
});
const emit = defineEmits(["update:setlist", "dirty"]);

const router = useRouter();
const store = useSongsStore();

const items = ref([]);
const status = ref("");
const error = ref("");
const picking = ref(false);
const shareOpen = ref(false);

// Edits are local until save(); the server copy only replaces them when clean.
const dirty = ref(false);
watch(() => props.setlist, (s) => {
  if (dirty.value) return;
  items.value = (s?.items || []).map((it) => ({ ...it }));
}, { immediate: true });
watch(dirty, (v) => emit("dirty", v));

// Where each song sits in the service (shown to the team on their schedule).
const SECTIONS = ["Opening", "Praise", "Worship", "Offering", "Response", "Closing", "Special"];
function sectionsFor(it) {
  return it.section && !SECTIONS.includes(it.section) ? [it.section, ...SECTIONS] : SECTIONS;
}

function keysFor(it) {
  return parseKey(it.original_key)?.minor ? MINOR_KEYS : MAJOR_KEYS;
}

// Every edit marks the list changed; nothing is sent yet.
function persist() {
  dirty.value = true;
}

// Save to the server; notify=true tells this service's lineup. Returns how many were told.
async function save(notify) {
  status.value = "Saving…";
  error.value = "";
  try {
    const r = await call(store.API + "save_setlist", {
      service_date: props.serviceDate,
      service_time: props.service,
      items: items.value.map(({ song, song_key, section, notes }) => ({ song, song_key, section, notes })),
      notify: notify ? 1 : 0,
    });
    dirty.value = false;
    emit("update:setlist", r);
    status.value = "Saved";
    setTimeout(() => { if (status.value === "Saved") status.value = ""; }, 1500);
    return r?.notified || 0;
  } catch (e) {
    status.value = "";
    error.value = e.message || "Could not save the setlist.";
    throw e;
  }
}

// Throw away unsaved edits.
function discard() {
  dirty.value = false;
  items.value = (props.setlist?.items || []).map((it) => ({ ...it }));
}
defineExpose({ save, discard, dirty });

function add(songs) {
  picking.value = false;
  items.value = [
    ...items.value,
    ...songs.map((s) => ({ song: s.name, title: s.title, song_key: "", section: "", original_key: s.song_key || "", language: s.language, notes: "" })),
  ];
  persist();
}
function move(i, d) {
  const j = i + d;
  if (j < 0 || j >= items.value.length) return;
  const list = [...items.value];
  [list[i], list[j]] = [list[j], list[i]];
  items.value = list;
  persist();
}
function remove(i) {
  items.value = items.value.filter((_, j) => j !== i);
  persist();
}

function notesChanged() {
  dirty.value = true;
}

async function setShare(enabled) {
  const r = await call(store.API + "set_setlist_share", { service_date: props.serviceDate, service_time: props.service, enabled: enabled ? 1 : 0 });
  emit("update:setlist", r);
}
</script>

<template>
  <div>
    <div class="flex items-center justify-between gap-2 mb-2">
      <div class="flex items-center gap-2">
        <span class="text-[10px] font-black uppercase tracking-widest text-ink-400">Setlist</span>
        <span v-if="status" class="text-[11px] font-medium" :class="status === 'Saved' ? 'text-emerald-700' : 'text-ink-400'">{{ status }}</span>
        <span v-else-if="dirty" class="text-[11px] font-semibold text-amber-700">Not saved yet</span>
      </div>
      <div class="flex items-center gap-1">
        <button
          v-if="setlist?.name && items.length"
          class="px-2.5 py-1 text-[11px] font-bold text-ink-600 hover:bg-ink-50 rounded-lg"
          @click="shareOpen = true"
        >{{ setlist.share_enabled ? "Shared" : "Share" }}</button>
        <button
          v-if="setlist?.name && items.length"
          class="px-2.5 py-1 text-[11px] font-bold text-rose-700 hover:bg-rose-50 rounded-lg ring-1 ring-rose-200"
          @click="router.push(`/music/setlist/${encodeURIComponent(setlist.name)}`)"
        >Practice ▸</button>
      </div>
    </div>

    <div v-if="error" class="mb-2 px-3 py-2 rounded-lg bg-rose-50 text-rose-800 text-xs">{{ error }}</div>

    <div v-if="items.length" class="rounded-xl ring-1 ring-ink-100 divide-y divide-ink-100 overflow-hidden">
      <div v-for="(it, i) in items" :key="it.song + i" class="px-3 py-2 flex items-center gap-2 bg-white">
        <span class="text-[10px] font-black text-ink-400 w-4 shrink-0">{{ i + 1 }}</span>
        <div class="min-w-0 flex-1">
          <RouterLink :to="`/music/songs/${encodeURIComponent(it.song)}`" class="block text-sm font-semibold text-ink-900 truncate hover:text-rose-700">{{ it.title }}</RouterLink>
          <select
            v-model="it.section"
            class="sm:hidden mt-0.5 text-[11px] font-semibold text-rose-700 bg-transparent outline-none"
            :aria-label="`Section for ${it.title}`"
            @change="persist"
          >
            <option value="">+ Section</option>
            <option v-for="sec in sectionsFor(it)" :key="sec" :value="sec">{{ sec }}</option>
          </select>
          <input
            v-model="it.notes"
            placeholder="Note for the team (optional)"
            class="w-full text-[11px] text-ink-600 bg-transparent outline-none placeholder:text-ink-300 focus:text-ink-900"
            @input="notesChanged"
          />
        </div>
        <select
          v-model="it.section"
          class="h-8 w-[5.75rem] px-1 text-[11px] font-semibold bg-ink-50 border border-ink-200 rounded-lg outline-none focus:border-rose-500 shrink-0 hidden sm:block"
          :aria-label="`Section for ${it.title}`"
          @change="persist"
        >
          <option value="">Section</option>
          <option v-for="sec in sectionsFor(it)" :key="sec" :value="sec">{{ sec }}</option>
        </select>
        <select
          v-model="it.song_key"
          class="h-8 w-[4.75rem] px-1 text-xs font-bold bg-ink-50 border border-ink-200 rounded-lg outline-none focus:border-rose-500 shrink-0"
          :aria-label="`Key for ${it.title}`"
          @change="persist"
        >
          <option value="">{{ it.original_key ? it.original_key + " ·orig" : "Key" }}</option>
          <option v-for="k in keysFor(it)" :key="k" :value="k">{{ k }}</option>
        </select>
        <div class="flex flex-col shrink-0">
          <button class="w-6 h-4 text-[10px] text-ink-400 hover:text-ink-800 disabled:opacity-20" :disabled="i === 0" :aria-label="`Move ${it.title} up`" @click="move(i, -1)">▲</button>
          <button class="w-6 h-4 text-[10px] text-ink-400 hover:text-ink-800 disabled:opacity-20" :disabled="i === items.length - 1" :aria-label="`Move ${it.title} down`" @click="move(i, 1)">▼</button>
        </div>
        <button class="w-6 h-6 text-ink-300 hover:text-rose-700 shrink-0" :aria-label="`Remove ${it.title}`" @click="remove(i)">✕</button>
      </div>
    </div>

    <button
      class="mt-2 w-full py-2 text-xs font-bold text-rose-700 rounded-xl border border-dashed border-rose-300 hover:bg-rose-50"
      @click="picking = true"
    >+ Add songs from the library</button>

    <SongPickerModal v-if="picking" :exclude="items.map((it) => it.song)" @close="picking = false" @pick="add" />
    <ShareLink
      v-if="shareOpen && setlist"
      :title="`Setlist · ${serviceDate} · ${service}`"
      kind="setlist"
      :enabled="!!setlist.share_enabled"
      :url="setlist.share_url"
      :set-shared="setShare"
      @close="shareOpen = false"
    />
  </div>
</template>
