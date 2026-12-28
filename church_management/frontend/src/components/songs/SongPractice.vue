<script setup>
/**
 * Full-screen, read-only practice view for one song: instrument views
 * (keys / guitar with capo / bass / lyrics), transpose, text size, stage
 * (dark) mode, two columns and auto-scroll. Slots: `top` (page bar) and
 * `bottom` (setlist navigation).
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import ChordChart from "@/components/songs/ChordChart.vue";
import { usePersistedRef } from "@/composables/usePersistedRef";
import {
  MAJOR_KEYS, MINOR_KEYS, firstChord, keyPrefersFlats, parseKey,
  semitonesBetween, suggestCapo, transposeKey,
} from "@/utils/chords";
import { tagClass } from "@/utils/songTags";
import { arrangementChart, hasArrangement } from "@/utils/arrangement";

const props = defineProps({
  song: { type: Object, required: true },
  // Key to open in (a setlist's key for this service); blank = original.
  startKey: { type: String, default: "" },
  setlistNotes: { type: String, default: "" },
});

const INSTRUMENTS = [
  { id: "keys", label: "Keys" },
  { id: "guitar", label: "Guitar" },
  { id: "bass", label: "Bass" },
  { id: "lyrics", label: "Lyrics" },
];

const instrument = usePersistedRef("cm-practice-instrument", "keys");
const fontSize = usePersistedRef("cm-practice-font", 18);
const dark = usePersistedRef("cm-practice-dark", false);
const columns = usePersistedRef("cm-practice-columns", false);
// Follow the arrangement notes' order when the song has one (remembered).
const arranged = usePersistedRef("cm-practice-arranged", true);
const scrollSpeed = usePersistedRef("cm-practice-speed", 3);

const semis = ref(0);
const capoBySong = ref({});
const scroller = ref(null);
const scrolling = ref(false);
const showNotes = ref(true);
// Arrangement notes are stored one per line and shown as pills.
const canArrange = computed(() => hasArrangement(props.song.chart, props.song.notes));
const displayChart = computed(() =>
  canArrange.value && arranged.value ? arrangementChart(props.song.chart, props.song.notes) : props.song.chart
);
const noteList = computed(() => (props.song.notes || "").split("\n").map((n) => n.trim()).filter(Boolean));

const baseKey = computed(() => props.song.song_key || firstChord(props.song.chart));
const keyIsGuessed = computed(() => !props.song.song_key && !!baseKey.value);
const isMinor = computed(() => parseKey(baseKey.value)?.minor || false);
const keyOptions = computed(() => (isMinor.value ? MINOR_KEYS : MAJOR_KEYS));
const currentKey = computed(() => (baseKey.value ? transposeKey(baseKey.value, semis.value) : ""));

const capo = computed({
  get: () => capoBySong.value[props.song.name] || 0,
  set: (v) => { capoBySong.value = { ...capoBySong.value, [props.song.name]: Number(v) || 0 }; },
});
const suggestedCapo = computed(() => (currentKey.value ? suggestCapo(currentKey.value) : 0));
const shapesKey = computed(() => (currentKey.value ? transposeKey(currentKey.value, -capo.value) : ""));

const chartSemis = computed(() => (instrument.value === "guitar" ? semis.value - capo.value : semis.value));
const flats = computed(() => {
  const key = instrument.value === "guitar" ? shapesKey.value : currentKey.value;
  return key ? keyPrefersFlats(key) : false;
});
const chartMode = computed(() =>
  instrument.value === "bass" ? "bass" : instrument.value === "lyrics" ? "lyrics" : "chords"
);

let raf = 0; // auto-scroll frame; the watcher below may stop it right away
function resetKey() {
  semis.value = props.startKey && baseKey.value ? semitonesBetween(baseKey.value, props.startKey) : 0;
}
watch(() => [props.song.name, props.startKey], () => {
  resetKey();
  stopScroll();
  if (scroller.value) scroller.value.scrollTop = 0;
}, { immediate: true });

function pickKey(key) {
  semis.value = semitonesBetween(baseKey.value, key);
}
function step(d) {
  semis.value = ((semis.value + d + 17) % 12) - 5; // keep within −5…+6
}
function zoom(d) {
  fontSize.value = Math.min(40, Math.max(12, fontSize.value + d));
}

// --- Auto-scroll -------------------------------------------------------------
let lastTs = 0;
let carry = 0;
function tick(ts) {
  const el = scroller.value;
  if (!el || !scrolling.value) return;
  if (lastTs) {
    carry += ((ts - lastTs) / 1000) * scrollSpeed.value * 9;
    const whole = Math.floor(carry);
    if (whole) {
      el.scrollTop += whole;
      carry -= whole;
    }
    if (el.scrollTop + el.clientHeight >= el.scrollHeight - 1) {
      stopScroll();
      return;
    }
  }
  lastTs = ts;
  raf = requestAnimationFrame(tick);
}
function startScroll() {
  scrolling.value = true;
  lastTs = 0;
  carry = 0;
  raf = requestAnimationFrame(tick);
}
function stopScroll() {
  scrolling.value = false;
  cancelAnimationFrame(raf);
}
function toggleScroll() {
  scrolling.value ? stopScroll() : startScroll();
}

// Keep the screen on while practising (where the browser supports it).
let wakeLock = null;
async function lockScreen() {
  try {
    if ("wakeLock" in navigator && document.visibilityState === "visible") {
      wakeLock = await navigator.wakeLock.request("screen");
    }
  } catch {}
}
function onVisible() {
  if (document.visibilityState === "visible") lockScreen();
}
onMounted(() => {
  lockScreen();
  document.addEventListener("visibilitychange", onVisible);
});
onBeforeUnmount(() => {
  stopScroll();
  document.removeEventListener("visibilitychange", onVisible);
  try { wakeLock?.release(); } catch {}
});

defineExpose({ stopScroll });

const btn = computed(() =>
  dark.value
    ? "bg-ink-800 text-ink-100 hover:bg-ink-700 ring-ink-700"
    : "bg-white text-ink-700 hover:bg-ink-50 ring-ink-200"
);
</script>

<template>
  <div class="h-[100dvh] flex flex-col" :class="dark ? 'bg-ink-900' : 'bg-[#faf8f4]'">
    <slot name="top" :dark="dark" />

    <!-- Toolbar -->
    <div
      class="shrink-0 border-b px-3 py-2 flex items-center gap-2 overflow-x-auto no-scrollbar"
      :class="dark ? 'border-ink-800 bg-ink-900' : 'border-ink-100 bg-white'"
    >
      <div class="flex rounded-lg p-0.5 shrink-0" :class="dark ? 'bg-ink-800' : 'bg-ink-100'" role="group" aria-label="Instrument">
        <button
          v-for="i in INSTRUMENTS" :key="i.id"
          class="px-2.5 py-1.5 text-xs font-bold rounded-md transition"
          :class="instrument === i.id
            ? (dark ? 'bg-rose-600 text-white' : 'bg-white text-rose-700 shadow-sm')
            : (dark ? 'text-ink-300' : 'text-ink-500')"
          :aria-pressed="instrument === i.id"
          @click="instrument = i.id"
        >{{ i.label }}</button>
      </div>

      <div v-if="instrument !== 'lyrics'" class="flex items-center gap-1 shrink-0">
        <button class="w-8 h-8 rounded-lg ring-1 text-sm font-bold" :class="btn" aria-label="Transpose down" @click="step(-1)">−</button>
        <select
          v-if="baseKey"
          :value="currentKey"
          class="h-8 rounded-lg ring-1 text-xs font-bold px-1.5 outline-none"
          :class="btn"
          aria-label="Key"
          @change="pickKey($event.target.value)"
        >
          <option v-for="k in keyOptions" :key="k" :value="k">{{ k }}{{ k === baseKey ? " (orig)" : "" }}</option>
          <option v-if="!keyOptions.includes(currentKey)" :value="currentKey">{{ currentKey }}</option>
        </select>
        <span v-else class="text-xs font-bold px-1" :class="dark ? 'text-ink-200' : 'text-ink-700'">{{ semis > 0 ? "+" : "" }}{{ semis }}</span>
        <button class="w-8 h-8 rounded-lg ring-1 text-sm font-bold" :class="btn" aria-label="Transpose up" @click="step(1)">+</button>
      </div>

      <div v-if="instrument === 'guitar'" class="flex items-center gap-1 shrink-0">
        <label class="text-[10px] font-black uppercase tracking-widest" :class="dark ? 'text-ink-400' : 'text-ink-400'">Capo</label>
        <select v-model.number="capo" class="h-8 rounded-lg ring-1 text-xs font-bold px-1.5 outline-none" :class="btn">
          <option v-for="n in 10" :key="n - 1" :value="n - 1">{{ n - 1 }}</option>
        </select>
        <button
          v-if="suggestedCapo && suggestedCapo !== capo"
          class="h-8 px-2 rounded-lg text-[11px] font-bold whitespace-nowrap"
          :class="dark ? 'bg-amber-500/20 text-amber-200' : 'bg-amber-50 text-amber-800'"
          @click="capo = suggestedCapo"
        >Try capo {{ suggestedCapo }}</button>
      </div>

      <div v-if="canArrange" class="flex rounded-lg p-0.5 shrink-0" :class="dark ? 'bg-ink-800' : 'bg-ink-100'" role="group" aria-label="Song order">
        <button
          v-for="opt in [{ v: true, l: 'Arranged' }, { v: false, l: 'As written' }]" :key="opt.l"
          class="px-2.5 py-1.5 text-xs font-bold rounded-md"
          :class="arranged === opt.v ? (dark ? 'bg-rose-600 text-white' : 'bg-white text-rose-700 shadow-sm') : (dark ? 'text-ink-300' : 'text-ink-500')"
          :aria-pressed="arranged === opt.v"
          @click="arranged = opt.v"
        >{{ opt.l }}</button>
      </div>

      <div class="flex-1" />

      <div class="flex items-center gap-1 shrink-0">
        <button class="w-8 h-8 rounded-lg ring-1 text-[11px] font-bold" :class="btn" aria-label="Smaller text" @click="zoom(-2)">A−</button>
        <button class="w-8 h-8 rounded-lg ring-1 text-sm font-bold" :class="btn" aria-label="Larger text" @click="zoom(2)">A+</button>
        <button
          class="hidden md:inline-flex h-8 px-2 items-center rounded-lg ring-1 text-[11px] font-bold"
          :class="[btn, columns ? (dark ? '!bg-rose-600 !text-white' : '!bg-rose-50 !text-rose-700') : '']"
          :aria-pressed="columns"
          @click="columns = !columns"
        >2 col</button>
        <button
          class="w-8 h-8 rounded-lg ring-1 flex items-center justify-center"
          :class="btn"
          :aria-label="dark ? 'Light mode' : 'Stage (dark) mode'"
          @click="dark = !dark"
        >
          <svg v-if="dark" class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/><path stroke-linecap="round" d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
          <svg v-else class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>
        </button>
      </div>
    </div>

    <!-- Song -->
    <div ref="scroller" class="flex-1 overflow-y-auto" @wheel.passive="stopScroll" @touchstart.passive="stopScroll">
      <div class="max-w-5xl mx-auto px-4 sm:px-8 pt-6 pb-32">
        <h1 class="font-display font-extrabold leading-tight" :class="dark ? 'text-white' : 'text-ink-900'" :style="{ fontSize: Math.round(fontSize * 1.45) + 'px' }">
          {{ song.title }}
        </h1>
        <div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[13px]" :class="dark ? 'text-ink-300' : 'text-ink-500'">
          <span v-if="song.artist">{{ song.artist }}</span>
          <span v-if="currentKey && instrument !== 'lyrics'" class="font-bold" :class="dark ? 'text-amber-300' : 'text-rose-700'">
            Key {{ currentKey }}<span v-if="keyIsGuessed" class="font-normal"> (from first chord)</span>
            <template v-if="instrument === 'guitar' && capo"> · Capo {{ capo }}, play {{ shapesKey }} shapes</template>
          </span>
          <span v-if="song.tempo">{{ song.tempo }} BPM</span>
          <span v-if="song.time_signature">{{ song.time_signature }}</span>
          <span v-if="instrument === 'bass'" class="text-[11px] font-semibold uppercase tracking-wider">Bass notes only</span>
        </div>
        <div v-if="song.tags?.length" class="mt-2 flex flex-wrap gap-1">
          <span v-for="t in song.tags" :key="t.name" class="px-2 py-0.5 rounded-full text-[10px] font-bold" :class="tagClass(t.color, dark)">{{ t.name }}</span>
        </div>

        <div
          v-if="(setlistNotes || song.notes) && showNotes"
          class="mt-4 rounded-xl px-4 py-3 text-[13px] relative"
          :class="dark ? 'bg-ink-800 text-ink-200' : 'bg-amber-50 text-amber-900 ring-1 ring-amber-100'"
        >
          <button class="absolute top-2 right-3 text-xs opacity-60 hover:opacity-100" aria-label="Hide notes" @click="showNotes = false">✕</button>
          <div v-if="setlistNotes"><span class="font-bold">This service:</span> {{ setlistNotes }}</div>
          <div v-if="noteList.length" class="flex flex-wrap gap-1.5" :class="setlistNotes ? 'mt-2' : 'pr-5'">
            <span
              v-for="(n, i) in noteList" :key="i"
              class="px-2.5 py-0.5 rounded-full text-[12px] font-semibold"
              :class="dark ? 'bg-ink-700 text-ink-100' : 'bg-white text-amber-900 ring-1 ring-amber-200'"
            >{{ n }}</span>
          </div>
        </div>

        <div class="mt-6">
          <ChordChart
            :chart="displayChart"
            :semitones="chartSemis"
            :flats="flats"
            :mode="chartMode"
            :font-size="fontSize"
            :dark="dark"
            :columns="columns"
          />
        </div>
      </div>
    </div>

    <!-- Auto-scroll -->
    <div class="fixed right-4 z-30 flex items-center gap-1 rounded-full shadow-xl ring-1 p-1"
         :class="[dark ? 'bg-ink-800 ring-ink-700' : 'bg-white ring-ink-200', $slots.bottom ? 'bottom-20' : 'bottom-5']">
      <button v-if="scrolling" class="w-8 h-8 rounded-full text-sm font-bold" :class="dark ? 'text-ink-200' : 'text-ink-600'" aria-label="Slower" @click="scrollSpeed = Math.max(1, scrollSpeed - 1)">−</button>
      <span v-if="scrolling" class="text-[11px] font-bold w-4 text-center" :class="dark ? 'text-ink-200' : 'text-ink-600'">{{ scrollSpeed }}</span>
      <button v-if="scrolling" class="w-8 h-8 rounded-full text-sm font-bold" :class="dark ? 'text-ink-200' : 'text-ink-600'" aria-label="Faster" @click="scrollSpeed = Math.min(10, scrollSpeed + 1)">+</button>
      <button
        class="h-10 px-4 rounded-full text-xs font-bold text-white flex items-center gap-1.5"
        :class="scrolling ? 'bg-ink-600' : 'bg-rose-600 hover:bg-rose-700'"
        @click="toggleScroll"
      >
        <svg v-if="scrolling" class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>
        <svg v-else class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="currentColor"><path d="M7 5v14l11-7z"/></svg>
        {{ scrolling ? "Pause" : "Auto-scroll" }}
      </button>
    </div>

    <slot name="bottom" :dark="dark" />
  </div>
</template>

<style scoped>
.no-scrollbar { scrollbar-width: none; }
.no-scrollbar::-webkit-scrollbar { display: none; }
</style>
