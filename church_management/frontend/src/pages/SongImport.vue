<script setup>
/**
 * Bulk-import song PDFs: upload → server reads text and converts
 * chords-above-lyrics → review each draft → save. Imported songs are
 * flagged "needs review" until someone checks the chords.
 */
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { useSongsStore } from "@/stores/songs";
import { MAJOR_KEYS, MINOR_KEYS } from "@/utils/chords";
import { tagClass } from "@/utils/songTags";
import MusicHeader from "@/components/MusicHeader.vue";
import ChordChart from "@/components/songs/ChordChart.vue";
import TagPicker from "@/components/songs/TagPicker.vue";

const router = useRouter();
const store = useSongsStore();

const step = ref("setup"); // setup | review | done
const files = ref([]);
const language = ref("English");
const tags = ref([]);
const split = ref("file");
const drafts = ref([]);
const failures = ref([]);
const progress = ref({ done: 0, total: 0 });
const busy = ref(false);
const error = ref("");
const created = ref([]);
const open = ref(null); // index of expanded draft
const dragging = ref(false);

onMounted(() => store.loadTags().catch(() => {}));

function addFiles(list) {
  const pdfs = [...list].filter((f) => f.type === "application/pdf" || /\.pdf$/i.test(f.name));
  const seen = new Set(files.value.map((f) => f.name + f.size));
  files.value = [...files.value, ...pdfs.filter((f) => !seen.has(f.name + f.size))];
}
function onDrop(e) {
  dragging.value = false;
  addFiles(e.dataTransfer?.files || []);
}
function removeFile(i) {
  files.value = files.value.filter((_, j) => j !== i);
}

async function upload(file) {
  const fd = new FormData();
  fd.append("file", file, file.name);
  fd.append("is_private", "1");
  fd.append("folder", "Home/Attachments");
  const res = await fetch("/api/method/upload_file", {
    method: "POST",
    headers: { "X-Frappe-CSRF-Token": window.csrfToken || "" },
    body: fd,
  });
  if (!res.ok) throw new Error(`Upload failed (${res.status})`);
  const json = await res.json();
  return json.message?.file_url;
}

async function processOne(file) {
  try {
    const fileUrl = await upload(file);
    const parsed = await call(store.API + "parse_pdf", { file_url: fileUrl, split: split.value });
    for (const d of parsed) {
      if (d.error) {
        failures.value.push({ name: file.name, error: d.error });
        continue;
      }
      drafts.value.push({
        ...d,
        language: language.value,
        tags: [...tags.value],
        include: !d.duplicate_of,
      });
    }
  } catch (e) {
    failures.value.push({ name: file.name, error: e.message || "Could not read this file." });
  } finally {
    progress.value.done += 1;
  }
}

async function start() {
  if (!files.value.length) return;
  busy.value = true;
  error.value = "";
  drafts.value = [];
  failures.value = [];
  progress.value = { done: 0, total: files.value.length };
  // A few at a time: fast enough, and gentle on the server.
  const queue = [...files.value];
  const workers = Array.from({ length: Math.min(3, queue.length) }, async () => {
    while (queue.length) await processOne(queue.shift());
  });
  await Promise.all(workers);
  // Keep file order (and page order) stable for review.
  const order = new Map(files.value.map((f, i) => [f.name, i]));
  drafts.value.sort((a, b) => (order.get(a.file_name) ?? 0) - (order.get(b.file_name) ?? 0) || (a.page || 0) - (b.page || 0));
  busy.value = false;
  step.value = "review";
}

function mergeIntoPrevious(i) {
  const prev = drafts.value[i - 1];
  const cur = drafts.value[i];
  prev.chart = [prev.chart, cur.chart].filter(Boolean).join("\n\n");
  prev.has_chords = prev.has_chords || cur.has_chords;
  drafts.value.splice(i, 1);
  open.value = i - 1;
}

const selected = computed(() => drafts.value.filter((d) => d.include && d.title.trim()));
const counts = computed(() => ({
  duplicates: drafts.value.filter((d) => d.duplicate_of).length,
  scanned: drafts.value.filter((d) => d.no_text).length,
  noChords: drafts.value.filter((d) => !d.no_text && !d.has_chords).length,
}));

function setAll(v) {
  drafts.value.forEach((d) => (d.include = v));
}

async function save() {
  busy.value = true;
  error.value = "";
  created.value = [];
  try {
    const list = selected.value.map((d) => ({
      title: d.title.trim(), language: d.language, tags: d.tags, chart: d.chart,
      song_key: d.song_key, notes: d.notes, file_url: d.file_url,
    }));
    for (let i = 0; i < list.length; i += 20) {
      const r = await call(store.API + "create_songs", { songs: list.slice(i, i + 20) });
      created.value.push(...(r || []));
    }
    store.load(true).catch(() => {});
    step.value = "done";
  } catch (e) {
    error.value = (e.message || "Saving failed.") + (created.value.length ? ` ${created.value.length} songs were saved before the error.` : "");
  } finally {
    busy.value = false;
  }
}

function reset() {
  step.value = "setup";
  files.value = [];
  drafts.value = [];
  failures.value = [];
  created.value = [];
}

const input = "w-full px-3 py-2 bg-ink-50 border border-ink-200 rounded-lg text-sm focus:bg-white focus:border-rose-500 outline-none";
const label = "text-[10px] font-black uppercase tracking-widest text-ink-400";
</script>

<template>
  <div class="bg-[#f0eee9] min-h-full">
    <div class="max-w-4xl mx-auto bg-white min-h-screen shadow">
      <MusicHeader title="Import song PDFs" subtitle="Typed PDFs with chords above the lyrics convert automatically">
        <button class="px-3 py-1.5 text-xs font-medium text-ink-600 hover:bg-ink-50 rounded-lg" @click="router.push('/music/songs')">Library</button>
      </MusicHeader>

      <!-- 1. Setup -->
      <div v-if="step === 'setup'" class="p-4 sm:p-6 space-y-5">
        <label
          class="block rounded-2xl border-2 border-dashed px-6 py-10 text-center cursor-pointer transition"
          :class="dragging ? 'border-rose-400 bg-rose-50' : 'border-ink-200 hover:border-rose-300 hover:bg-rose-50/40'"
          @dragover.prevent="dragging = true"
          @dragleave="dragging = false"
          @drop.prevent="onDrop"
        >
          <input type="file" accept="application/pdf,.pdf" multiple class="sr-only" @change="addFiles($event.target.files); $event.target.value = ''" />
          <div class="text-3xl mb-2">📄</div>
          <div class="font-bold text-ink-900">Choose PDFs or drop them here</div>
          <div class="text-xs text-ink-500 mt-1">Select many at once. Download the Google Drive folder first, then pick the files.</div>
        </label>

        <div v-if="files.length" class="rounded-xl ring-1 ring-ink-100 divide-y divide-ink-100 max-h-60 overflow-y-auto">
          <div v-for="(f, i) in files" :key="f.name + f.size" class="px-4 py-2 flex items-center gap-3 text-sm">
            <span class="flex-1 truncate text-ink-800">{{ f.name }}</span>
            <span class="text-[11px] text-ink-400">{{ Math.max(1, Math.round(f.size / 1024)) }} KB</span>
            <button class="text-ink-400 hover:text-rose-700" :aria-label="`Remove ${f.name}`" @click="removeFile(i)">✕</button>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <div :class="label">Language of these songs</div>
            <div class="mt-1 flex rounded-lg bg-ink-100 p-0.5 w-fit">
              <button v-for="l in ['English', 'Filipino', 'Other']" :key="l"
                      class="px-4 py-1.5 text-xs font-bold rounded-md"
                      :class="language === l ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'"
                      @click="language = l">{{ l }}</button>
            </div>
            <p class="text-[11px] text-ink-500 mt-1">Import the English folder and the Filipino folder as two batches.</p>
          </div>
          <div>
            <div :class="label">Each PDF contains</div>
            <div class="mt-1 flex rounded-lg bg-ink-100 p-0.5 w-fit">
              <button class="px-4 py-1.5 text-xs font-bold rounded-md" :class="split === 'file' ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'" @click="split = 'file'">One song</button>
              <button class="px-4 py-1.5 text-xs font-bold rounded-md" :class="split === 'page' ? 'bg-white text-rose-700 shadow-sm' : 'text-ink-500'" @click="split = 'page'">One song per page</button>
            </div>
            <p class="text-[11px] text-ink-500 mt-1">Use "per page" for a songbook PDF. You can merge pages back together when reviewing.</p>
          </div>
          <div class="sm:col-span-2">
            <div :class="label" class="mb-1.5">Tags for every song in this batch (optional)</div>
            <TagPicker v-model="tags" />
          </div>
        </div>

        <div class="flex items-center justify-end gap-3 pt-2">
          <span v-if="busy" class="text-xs text-ink-500">Reading {{ progress.done }} of {{ progress.total }}…</span>
          <button
            class="px-5 py-2.5 text-sm font-bold bg-rose-600 text-white rounded-xl hover:bg-rose-700 disabled:bg-ink-300"
            :disabled="!files.length || busy"
            @click="start"
          >{{ busy ? "Reading PDFs…" : `Read ${files.length || ""} PDF${files.length === 1 ? "" : "s"}` }}</button>
        </div>
      </div>

      <!-- 2. Review -->
      <div v-else-if="step === 'review'">
        <div class="px-4 sm:px-6 py-4 border-b border-ink-100 space-y-2">
          <div class="text-sm text-ink-800">
            <b>{{ drafts.length }}</b> songs found in {{ progress.total }} files.
            Check titles and keys. Tap a song to see how its chords came out.
          </div>
          <div class="flex flex-wrap gap-2 text-[11px]">
            <span v-if="counts.duplicates" class="px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 ring-1 ring-amber-200">{{ counts.duplicates }} already in the library (unticked)</span>
            <span v-if="counts.scanned" class="px-2 py-0.5 rounded-full bg-ink-100 text-ink-700">{{ counts.scanned }} scanned (no text): PDF attached, type lyrics later</span>
            <span v-if="counts.noChords" class="px-2 py-0.5 rounded-full bg-ink-100 text-ink-700">{{ counts.noChords }} without chords</span>
            <span v-for="f in failures" :key="f.name" class="px-2 py-0.5 rounded-full bg-rose-50 text-rose-800 ring-1 ring-rose-200">{{ f.name }}: {{ f.error }}</span>
          </div>
          <div class="flex gap-3 text-[11px] font-semibold">
            <button class="text-rose-700 hover:underline" @click="setAll(true)">Tick all</button>
            <button class="text-ink-500 hover:underline" @click="setAll(false)">Untick all</button>
          </div>
        </div>

        <div class="divide-y divide-ink-100">
          <div v-for="(d, i) in drafts" :key="d.file_url + (d.page || '') + i" :class="d.include ? '' : 'bg-ink-50/70'">
            <div class="px-4 sm:px-6 py-3 flex items-center gap-3">
              <input v-model="d.include" type="checkbox" class="w-4 h-4 rounded border-ink-300 text-rose-600 focus:ring-rose-500 shrink-0" :aria-label="`Import ${d.title}`" />
              <div class="flex-1 min-w-0 space-y-1">
                <input v-model="d.title" class="w-full px-2 py-1 -mx-2 rounded-md text-sm font-bold text-ink-900 bg-transparent hover:bg-ink-50 focus:bg-white focus:ring-1 focus:ring-rose-400 outline-none" />
                <div class="flex flex-wrap items-center gap-1.5 text-[11px] text-ink-500">
                  <span class="truncate max-w-[14rem]">{{ d.file_name }}<template v-if="d.page"> · p.{{ d.page }}</template></span>
                  <span v-if="d.duplicate_of" class="px-1.5 rounded bg-amber-100 text-amber-800 font-semibold">In library ({{ d.duplicate_of }})</span>
                  <span v-if="d.no_text" class="px-1.5 rounded bg-ink-200 text-ink-700 font-semibold">Scanned</span>
                  <span v-else-if="!d.has_chords" class="px-1.5 rounded bg-ink-100 text-ink-600 font-semibold">No chords</span>
                  <span v-for="t in d.tags" :key="t" class="px-1.5 rounded-full font-bold" :class="tagClass(store.tagColor[t])">{{ t }}</span>
                </div>
              </div>
              <select v-model="d.song_key" class="h-8 w-[4.5rem] px-1 text-xs font-bold bg-ink-50 border border-ink-200 rounded-lg outline-none focus:border-rose-500" :title="d.key_guessed ? 'Guessed from the first chord' : 'Key'">
                <option value="">Key?</option>
                <option v-for="k in [...MAJOR_KEYS, ...MINOR_KEYS]" :key="k" :value="k">{{ k }}{{ d.key_guessed && k === d.song_key ? "?" : "" }}</option>
              </select>
              <button class="h-8 px-2 text-xs font-bold text-ink-500 hover:text-rose-700" :aria-expanded="open === i" @click="open = open === i ? null : i">
                {{ open === i ? "Close" : "Check" }}
              </button>
            </div>

            <div v-if="open === i" class="px-4 sm:px-6 pb-5 space-y-3">
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <div :class="label">Language</div>
                  <select v-model="d.language" :class="input" class="mt-1">
                    <option>English</option><option>Filipino</option><option>Other</option>
                  </select>
                </div>
                <div>
                  <div :class="label" class="mb-1">Tags</div>
                  <TagPicker v-model="d.tags" />
                </div>
              </div>
              <div class="grid grid-cols-1 lg:grid-cols-2 gap-3">
                <textarea v-model="d.chart" rows="14" spellcheck="false" class="w-full px-3 py-2 bg-ink-50 border border-ink-200 rounded-xl text-[12px] font-mono focus:bg-white focus:border-rose-500 outline-none" />
                <div class="rounded-xl ring-1 ring-ink-100 bg-[#faf8f4] p-4 max-h-[22rem] overflow-y-auto">
                  <ChordChart :chart="d.chart" :font-size="14" />
                </div>
              </div>
              <div class="flex flex-wrap gap-3 text-[11px] font-semibold">
                <a :href="d.file_url" target="_blank" rel="noopener" class="text-rose-700 hover:underline">Open PDF</a>
                <button v-if="split === 'page' && i > 0" class="text-ink-600 hover:underline" @click="mergeIntoPrevious(i)">Merge into the song above (continued page)</button>
              </div>
            </div>
          </div>
        </div>

        <div class="sticky bottom-16 md:bottom-0 z-20 px-4 py-3 bg-white/95 backdrop-blur border-t border-ink-100 flex items-center gap-3">
          <span v-if="error" class="text-xs text-rose-700 flex-1">{{ error }}</span>
          <span v-else class="text-xs text-ink-500 flex-1">{{ selected.length }} of {{ drafts.length }} will be imported, marked "needs review".</span>
          <button class="px-3 py-2 text-xs text-ink-500 hover:text-ink-700" @click="reset">Start over</button>
          <button class="px-5 py-2.5 text-sm font-bold bg-rose-600 text-white rounded-xl hover:bg-rose-700 disabled:bg-ink-300" :disabled="busy || !selected.length" @click="save">
            {{ busy ? "Saving…" : `Import ${selected.length}` }}
          </button>
        </div>
      </div>

      <!-- 3. Done -->
      <div v-else class="px-6 py-16 text-center space-y-3">
        <div class="text-4xl">✅</div>
        <div class="font-bold text-ink-900 text-lg">Imported {{ created.length }} songs</div>
        <p class="text-sm text-ink-500 max-w-md mx-auto">
          They are marked "needs review" in the library. Open each one, compare it with its PDF, and save it as reviewed.
        </p>
        <div class="flex justify-center gap-2 pt-2">
          <button class="px-4 py-2 text-sm font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700" @click="router.push('/music/songs')">Go to library</button>
          <button class="px-4 py-2 text-sm font-bold text-ink-700 rounded-lg ring-1 ring-ink-200 hover:bg-ink-50" @click="reset">Import more</button>
        </div>
      </div>
    </div>
  </div>
</template>
