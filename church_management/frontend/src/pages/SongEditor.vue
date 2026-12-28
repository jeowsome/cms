<script setup>
/**
 * Create / edit a song (Worship Leader). The chart is ChordPro text with a
 * live preview; pasting "chords above lyrics" converts it automatically.
 */
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { useUnsaved } from "@/utils/unsaved";
import { useWindowSize } from "@vueuse/core";
import { call } from "@/composables/useFrappeApi";
import { useSongsStore } from "@/stores/songs";
import { MAJOR_KEYS, MINOR_KEYS, diatonicChords, firstChord, parseChart } from "@/utils/chords";
import MusicHeader from "@/components/MusicHeader.vue";
import ChordChart from "@/components/songs/ChordChart.vue";
import TagPicker from "@/components/songs/TagPicker.vue";
import ChordPlacer from "@/components/songs/ChordPlacer.vue";
import NotePills from "@/components/songs/NotePills.vue";
import ArrangementPreview from "@/components/songs/ArrangementPreview.vue";

const route = useRoute();
const router = useRouter();
const store = useSongsStore();

const isNew = computed(() => !route.params.name);
const blank = () => ({
  name: null, title: "", language: "English", artist: "", song_key: "", tempo: null,
  time_signature: "", chart: "", notes: "", youtube_url: "", tags: [], needs_review: 0, source_pdf: "",
});
const form = ref(blank());
const saved = ref("");
const loading = ref(false);
const saving = ref(false);
const error = ref("");
const notice = ref("");
const pane = ref("edit"); // narrow screens: edit | preview | pdf
const rightPane = ref("preview"); // wide screens, beside the editor: preview | arrangement | pdf
const { width } = useWindowSize();
const wide = computed(() => width.value >= 1024);
// What the right-hand (or, on phones, the only) pane shows.
const shown = computed(() => (wide.value ? rightPane.value : pane.value));
const textarea = ref(null);
const customChord = ref("");
const confirmDelete = ref(false);

// "tap" = tap-to-place chord editor; "text" = raw ChordPro text (lyrics, sections).
const editMode = ref("text");

const SECTIONS = ["Intro", "Verse 1", "Verse 2", "Pre-Chorus", "Chorus", "Bridge", "Interlude", "Outro"];

onMounted(() => store.loadTags().catch(() => {}));

// Load on open, and again when the URL switches to another song (e.g. after
// "Duplicate", which reuses this page for the copy).
async function loadSong() {
  if (!["SongEdit", "SongNew"].includes(route.name)) return; // navigating away
  error.value = "";
  confirmDelete.value = false;
  if (isNew.value) {
    form.value = blank();
    saved.value = JSON.stringify(form.value);
    editMode.value = "text";
    return;
  }
  loading.value = true;
  try {
    const s = await call(store.API + "get_song", { name: route.params.name });
    form.value = { ...blank(), ...s, tags: (s.tags || []).map((t) => t.name) };
    saved.value = JSON.stringify(form.value);
    editMode.value = form.value.chart.trim() ? "tap" : "text";
    rightPane.value = s.source_pdf && s.needs_review ? "pdf" : "preview";
  } catch (e) {
    error.value = e.message || "Could not load this song.";
  } finally {
    loading.value = false;
  }
}
watch(() => route.params.name, loadSong, { immediate: true });


const dirty = computed(() => saved.value && JSON.stringify(form.value) !== saved.value);
useUnsaved(() => dirty.value && !saving.value);
onBeforeRouteLeave(() => {
  if (dirty.value && !saving.value) return window.confirm("Leave without saving your changes?");
});

const chartSection = ref(null);
function openArrangement() {
  rightPane.value = "arrangement";
  pane.value = "arrangement";
  chartSection.value?.scrollIntoView({ behavior: "smooth", block: "start" });
}

// Section labels in chart order ("Stanza 1", "Chorus", …) for note suggestions.
const sectionLabels = computed(() => {
  const out = [];
  for (const line of parseChart(form.value.chart)) {
    if (line.type === "section" && line.text && !out.includes(line.text)) out.push(line.text);
  }
  return out;
});

const paletteKey = computed(() => form.value.song_key || firstChord(form.value.chart) || "C");
const palette = computed(() => diatonicChords(paletteKey.value));

function insert(text) {
  const el = textarea.value;
  if (!el) {
    form.value.chart += text;
    return;
  }
  const { selectionStart: a, selectionEnd: b } = el;
  el.setRangeText(text, a, b, "end");
  form.value.chart = el.value;
  nextTick(() => el.focus());
}

function insertSection(label) {
  const el = textarea.value;
  const before = el ? el.value.slice(0, el.selectionStart) : form.value.chart;
  const lead = before && !before.endsWith("\n\n") ? (before.endsWith("\n") ? "\n" : "\n\n") : "";
  insert(`${lead}{c: ${label}}\n`);
}

function insertChord(chord) {
  if (chord) insert(`[${chord}]`);
}

async function onPaste(e) {
  const text = e.clipboardData?.getData("text/plain") || "";
  if (!text.includes("\n")) return; // single line: normal paste
  e.preventDefault();
  try {
    const r = await call(store.API + "convert_chart", { text });
    insert(r.chart);
    notice.value = r.converted ? "Converted chords above lyrics into inline chords. Check the preview." : "";
  } catch {
    insert(text);
  }
}

async function convertAll() {
  const r = await call(store.API + "convert_chart", { text: form.value.chart });
  if (r.converted) {
    form.value.chart = r.chart;
    notice.value = "Converted. Check the preview.";
  } else {
    notice.value = "Nothing to convert: no chord lines found above lyrics.";
  }
}

async function save(markReviewed = false) {
  if (!form.value.title.trim()) {
    error.value = "Enter a title.";
    return;
  }
  saving.value = true;
  error.value = "";
  try {
    const data = { ...form.value };
    if (markReviewed) data.needs_review = 0;
    const s = await call(store.API + "save_song", { data });
    form.value = { ...blank(), ...s, tags: (s.tags || []).map((t) => t.name) };
    saved.value = JSON.stringify(form.value);
    store.load(true).catch(() => {});
    router.replace(`/music/songs/${encodeURIComponent(s.name)}`);
  } catch (e) {
    error.value = e.message || "Could not save.";
  } finally {
    saving.value = false;
  }
}

// Copy the saved song and open the copy; this song stays as it is.
async function duplicate() {
  if (dirty.value && !window.confirm("Your unsaved changes stay on this song and won't be in the copy. Continue?")) return;
  saving.value = true;
  error.value = "";
  try {
    const name = await store.duplicate(form.value.name);
    saved.value = ""; // leaving on purpose; no "unsaved changes" prompt
    router.push(`/music/songs/${encodeURIComponent(name)}/edit`);
  } catch (e) {
    error.value = e.message || "Could not duplicate this song.";
  } finally {
    saving.value = false;
  }
}

async function remove() {
  saving.value = true;
  try {
    await call(store.API + "delete_song", { name: form.value.name });
    saved.value = "";
    store.load(true).catch(() => {});
    router.replace("/music/songs");
  } catch (e) {
    error.value = e.message || "Could not delete.";
    confirmDelete.value = false;
  } finally {
    saving.value = false;
  }
}

function cancel() {
  if (window.history.state?.back) router.back();
  else router.push(isNew.value ? "/music/songs" : `/music/songs/${encodeURIComponent(route.params.name)}`);
}

const input = "w-full px-3 py-2 bg-ink-50 border border-ink-200 rounded-lg text-sm focus:bg-white focus:border-rose-500 outline-none";
const label = "text-[10px] font-black uppercase tracking-widest text-ink-400";
</script>

<template>
  <div class="bg-[#f0eee9] min-h-full">
    <MusicHeader :title="isNew ? 'New song' : form.title || 'Edit song'" :subtitle="isNew ? 'Add lyrics and chords' : 'Edit song'">
      <button class="px-3 py-1.5 text-xs font-medium text-ink-600 hover:bg-ink-50 rounded-lg" @click="cancel">Cancel</button>
      <button
        v-if="form.needs_review && !isNew"
        class="hidden sm:inline-flex px-3 py-1.5 text-xs font-bold text-amber-800 bg-amber-50 ring-1 ring-amber-200 rounded-lg hover:bg-amber-100 disabled:opacity-50"
        :disabled="saving"
        @click="save(true)"
      >Save &amp; mark reviewed</button>
      <button class="px-3 py-1.5 text-xs font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700 disabled:bg-ink-300" :disabled="saving || loading" @click="save()">
        {{ saving ? "Saving…" : "Save" }}
      </button>
    </MusicHeader>
    <div class="max-w-6xl mx-auto bg-white min-h-screen shadow">

      <div v-if="loading" class="px-6 py-10 text-center text-sm text-ink-400">Loading…</div>

      <div v-else class="p-4 sm:p-6 space-y-6">
        <div v-if="error" class="px-3 py-2 rounded-lg bg-rose-50 text-rose-800 text-sm">{{ error }}</div>

        <!-- Details -->
        <section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="sm:col-span-2">
            <label :class="label" for="song-title">Title</label>
            <input id="song-title" v-model="form.title" :class="input" class="mt-1 !text-base font-semibold" placeholder="Song title" />
          </div>
          <div>
            <label :class="label" for="song-lang">Language</label>
            <select id="song-lang" v-model="form.language" :class="input" class="mt-1">
              <option>English</option>
              <option>Filipino</option>
              <option>Other</option>
            </select>
          </div>
          <div>
            <label :class="label" for="song-key">Original key</label>
            <select id="song-key" v-model="form.song_key" :class="input" class="mt-1">
              <option value="">Not set</option>
              <optgroup label="Major">
                <option v-for="k in MAJOR_KEYS" :key="k" :value="k">{{ k }}</option>
              </optgroup>
              <optgroup label="Minor">
                <option v-for="k in MINOR_KEYS" :key="k" :value="k">{{ k }}</option>
              </optgroup>
              <option v-if="form.song_key && !MAJOR_KEYS.includes(form.song_key) && !MINOR_KEYS.includes(form.song_key)" :value="form.song_key">{{ form.song_key }}</option>
            </select>
          </div>
          <div class="sm:col-span-2">
            <label :class="label" for="song-artist">Artist / composer</label>
            <input id="song-artist" v-model="form.artist" :class="input" class="mt-1" placeholder="Optional" />
          </div>
          <div>
            <label :class="label" for="song-tempo">Tempo (BPM)</label>
            <input id="song-tempo" v-model.number="form.tempo" type="number" min="20" max="300" :class="input" class="mt-1" placeholder="e.g. 72" />
          </div>
          <div>
            <label :class="label" for="song-time">Time signature</label>
            <input id="song-time" v-model="form.time_signature" :class="input" class="mt-1" placeholder="e.g. 4/4" />
          </div>
          <div class="sm:col-span-2 lg:col-span-4">
            <div :class="label" class="mb-1.5">Tags</div>
            <TagPicker v-model="form.tags" />
          </div>
        </section>

        <!-- Chart -->
        <section ref="chartSection" class="scroll-mt-24">
          <div class="flex flex-wrap items-center justify-between gap-3 mb-2">
            <div class="flex items-center gap-3">
              <div :class="label">Lyrics &amp; chords</div>
              <div class="flex rounded-lg bg-ink-100 p-0.5" role="tablist" aria-label="Editing mode">
                <button type="button" role="tab" :aria-selected="editMode === 'tap'"
                        class="px-3 py-1 text-xs font-bold rounded-md"
                        :class="editMode === 'tap' ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'"
                        @click="editMode = 'tap'">Tap chords</button>
                <button type="button" role="tab" :aria-selected="editMode === 'text'"
                        class="px-3 py-1 text-xs font-bold rounded-md"
                        :class="editMode === 'text' ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'"
                        @click="editMode = 'text'">Edit text</button>
              </div>
            </div>
            <div class="flex lg:hidden rounded-lg bg-ink-100 p-0.5">
              <button v-for="p in ['edit', 'preview', 'arrangement', ...(form.source_pdf ? ['pdf'] : [])]" :key="p"
                      class="px-2.5 py-1 text-xs font-bold rounded-md capitalize"
                      :class="pane === p ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'"
                      @click="pane = p">{{ p === "pdf" ? "PDF" : p }}</button>
            </div>
          </div>

          <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <!-- Editor -->
            <div v-if="editMode === 'tap'" :class="pane === 'edit' ? '' : 'hidden lg:block'">
              <ChordPlacer v-model="form.chart" :song-key="paletteKey" />
            </div>
            <div v-else :class="pane === 'edit' ? '' : 'hidden lg:block'">
              <div class="flex flex-wrap items-center gap-1.5 mb-2">
                <span class="text-[10px] font-bold text-ink-400 mr-1">Section</span>
                <button v-for="s in SECTIONS" :key="s" type="button"
                        class="px-2 py-1 text-[11px] font-semibold rounded-md bg-ink-50 ring-1 ring-ink-200 hover:bg-rose-50 hover:ring-rose-200"
                        @mousedown.prevent @click="insertSection(s)">{{ s }}</button>
              </div>
              <div class="flex flex-wrap items-center gap-1.5 mb-2">
                <span class="text-[10px] font-bold text-ink-400 mr-1">Chords in {{ paletteKey }}</span>
                <button v-for="c in palette" :key="c" type="button"
                        class="px-2 py-1 text-[11px] font-bold font-mono rounded-md bg-rose-50 text-rose-700 ring-1 ring-rose-200 hover:bg-rose-100"
                        @mousedown.prevent @click="insertChord(c)">{{ c }}</button>
                <input v-model="customChord" placeholder="Other…" class="w-20 px-2 py-1 text-[11px] font-mono bg-ink-50 border border-ink-200 rounded-md outline-none focus:border-rose-500"
                       @keydown.enter.prevent="insertChord(customChord.trim()); customChord = ''" />
              </div>
              <textarea
                ref="textarea"
                v-model="form.chart"
                rows="24"
                spellcheck="false"
                class="w-full px-3 py-2.5 bg-ink-50 border border-ink-200 rounded-xl text-[13px] leading-relaxed font-mono focus:bg-white focus:border-rose-500 outline-none"
                placeholder="{c: Verse 1}&#10;[G]Amazing [C]grace, how [G]sweet the sound&#10;&#10;Or paste a song with chords on the line above the lyrics. It converts automatically."
                @paste="onPaste"
              />
              <div class="mt-1.5 flex flex-wrap items-center justify-between gap-2">
                <p class="text-[11px] text-ink-500">
                  Type or paste lyrics here; place chords in <b>Tap chords</b>.
                  <code class="text-rose-700">{c: Chorus}</code> = section label.
                </p>
                <button type="button" class="text-[11px] font-bold text-rose-700 hover:underline" @click="convertAll">Convert chords-above-lyrics</button>
              </div>
              <p v-if="notice" class="mt-1 text-[11px] text-emerald-700">{{ notice }}</p>
            </div>

            <!-- Preview / PDF -->
            <div :class="pane === 'edit' ? 'hidden lg:block' : ''">
              <div class="hidden lg:flex rounded-lg bg-ink-100 p-0.5 mb-2 w-fit">
                <button v-for="p in ['preview', 'arrangement', ...(form.source_pdf ? ['pdf'] : [])]" :key="p"
                        class="px-3 py-1 text-xs font-bold rounded-md"
                        :class="rightPane === p ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'"
                        @click="rightPane = p">{{ { preview: "Preview", arrangement: "Arrangement", pdf: "Original PDF" }[p] }}</button>
              </div>
              <iframe
                v-if="form.source_pdf && shown === 'pdf'"
                :src="form.source_pdf"
                title="Original PDF"
                class="w-full h-[70vh] rounded-xl ring-1 ring-ink-200 bg-ink-50"
              />
              <div v-else-if="shown === 'arrangement'" class="space-y-3">
                <div>
                  <div :class="label" class="mb-1">Arrangement (order the team plays it)</div>
                  <NotePills v-model="form.notes" :sections="sectionLabels" />
                </div>
                <div class="max-h-[70vh] overflow-y-auto pr-1">
                  <ArrangementPreview v-model:notes="form.notes" :chart="form.chart" editable />
                </div>
              </div>
              <div v-else class="rounded-xl ring-1 ring-ink-100 bg-[#faf8f4] p-5 min-h-[300px] max-h-[75vh] overflow-y-auto">
                <div class="font-display font-extrabold text-xl text-ink-900 mb-4">{{ form.title || "Untitled" }}</div>
                <ChordChart :chart="form.chart" :font-size="16" />
              </div>
            </div>
          </div>
        </section>

        <!-- More -->
        <section class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <div :class="label" class="mb-1">Arrangement</div>
            <button
              type="button"
              class="w-full text-left px-3 py-2.5 bg-ink-50 border border-ink-200 rounded-lg text-sm hover:border-rose-300"
              @click="openArrangement"
            >
              <span v-if="form.notes.trim()" class="text-ink-800">{{ form.notes.split("\n").filter((l) => l.trim()).join(" → ") }}</span>
              <span v-else class="text-ink-400">No arrangement yet.</span>
              <span class="block text-[11px] font-bold text-rose-700 mt-0.5">Edit in the Arrangement tab ↑</span>
            </button>
          </div>
          <div class="space-y-4">
            <div>
              <label :class="label" for="song-link">Reference video / audio link</label>
              <input id="song-link" v-model="form.youtube_url" type="url" :class="input" class="mt-1" placeholder="https://youtube.com/…" />
            </div>
            <label v-if="!isNew" class="flex items-center gap-2 text-sm text-ink-700">
              <input v-model="form.needs_review" type="checkbox" :true-value="1" :false-value="0" class="rounded border-ink-300 text-rose-600 focus:ring-rose-500" />
              Needs review (chords not checked yet)
            </label>
          </div>
        </section>

        <div v-if="!isNew" class="pt-4 border-t border-ink-100 flex items-center gap-3">
          <template v-if="confirmDelete">
            <span class="text-sm text-ink-700">Delete “{{ form.title }}”? This can't be undone.</span>
            <button class="px-3 py-1.5 text-xs font-bold bg-rose-700 text-white rounded-lg" :disabled="saving" @click="remove">Delete song</button>
            <button class="text-xs text-ink-500 hover:underline" @click="confirmDelete = false">Keep</button>
          </template>
          <template v-else>
            <button class="text-xs font-semibold text-ink-600 hover:text-rose-700 disabled:opacity-50" :disabled="saving" @click="duplicate">
              Duplicate as a new version…
            </button>
            <span class="text-ink-200">·</span>
            <button class="text-xs font-semibold text-ink-400 hover:text-rose-700" @click="confirmDelete = true">Delete this song…</button>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>
