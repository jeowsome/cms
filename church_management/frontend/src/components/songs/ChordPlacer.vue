<script setup>
/**
 * Tap-to-place chord editor. Every lyric line gets a chord lane above it:
 *  - tap the lane (or a letter) to open a chord picker at that spot;
 *  - or pick a chord in the palette first, then each tap places it at once;
 *  - tap a placed chord to change/remove it, drag it sideways to move it.
 * Lyrics use a monospace grid so a chord sits exactly over its letter.
 * v-model is the ChordPro chart text.
 */
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { chartToRows, chordsInChart, diatonicChords, rowsToChart } from "@/utils/chords";

const props = defineProps({
  modelValue: { type: String, default: "" },
  songKey: { type: String, default: "" },
});
const emit = defineEmits(["update:modelValue"]);

const rows = computed(() => chartToRows(props.modelValue));
const palette = computed(() => {
  const out = [...diatonicChords(props.songKey || "C")];
  for (const c of chordsInChart(props.modelValue)) if (!out.includes(c)) out.push(c);
  return out;
});

const armed = ref(null); // chord placed on every tap, or null → tapping opens the picker
const customChord = ref("");
const picker = ref(null); // { row, pos, existing, left, top, word, letter }
const pickerInput = ref("");
const pickerInputEl = ref(null);
const hover = ref(null); // { row, pos }
const drag = ref(null); // { row, from, pos, startX, moved }
const history = ref([]);
const probe = ref(null);
const root = ref(null);
const narrow = ref(false);

// --- Mutations -----------------------------------------------------------------
function commit(mutate) {
  const r = chartToRows(props.modelValue);
  mutate(r);
  const next = rowsToChart(r);
  if (next === props.modelValue) return;
  history.value = [...history.value.slice(-199), props.modelValue];
  emit("update:modelValue", next);
}
function setChord(rowIndex, pos, chord) {
  commit((r) => {
    const row = r[rowIndex];
    row.chords = row.chords.filter((c) => c.pos !== pos);
    if (chord) row.chords.push({ pos, chord });
  });
}
function moveChord(rowIndex, from, to) {
  commit((r) => {
    const row = r[rowIndex];
    const c = row.chords.find((x) => x.pos === from);
    if (!c) return;
    row.chords = row.chords.filter((x) => x.pos !== from && x.pos !== to);
    row.chords.push({ pos: to, chord: c.chord });
  });
}
function attachBelow(rowIndex) {
  commit((r) => {
    // Merge: chords already on the lyric line win where both have one.
    const below = r[rowIndex + 1];
    const taken = new Set(below.chords.map((c) => c.pos));
    below.chords = [...below.chords, ...r[rowIndex].chords.filter((c) => !taken.has(c.pos))];
    r.splice(rowIndex, 1);
  });
}
function undo() {
  if (!history.value.length) return;
  const prev = history.value[history.value.length - 1];
  history.value = history.value.slice(0, -1);
  emit("update:modelValue", prev);
  picker.value = null;
}

// A chord-only line sitting right above a lyric line — the "typed spaces
// then [Em]" pattern. Offer to attach its chords to that line.
function canAttach(i) {
  const row = rows.value[i];
  const next = rows.value[i + 1];
  return row.type === "line" && !row.text.trim() && row.chords.length &&
    next?.type === "line" && !!next.text.trim();
}

// --- Geometry --------------------------------------------------------------------
function chWidth() {
  return probe.value ? probe.value.getBoundingClientRect().width / 10 : 9;
}
function posFromEvent(e) {
  const grid = e.currentTarget.closest("[data-grid]");
  const x = e.clientX - grid.getBoundingClientRect().left;
  return Math.max(0, Math.floor(x / chWidth()));
}
function rowWidth(row) {
  const end = Math.max(row.text.length, ...row.chords.map((c) => c.pos + c.chord.length + 1), 0);
  return end + 10; // room to add chords past the end of the line
}
function wordAt(text, pos) {
  if (pos >= text.length || !text[pos].trim()) return { word: "", letter: "" };
  let a = pos;
  let b = pos;
  while (a > 0 && text[a - 1].trim()) a--;
  while (b < text.length && text[b].trim()) b++;
  return { word: text.slice(a, b), letter: text[pos] };
}

// --- Interaction -----------------------------------------------------------------
function onGridClick(e, rowIndex) {
  const pos = posFromEvent(e);
  if (armed.value) {
    setChord(rowIndex, pos, armed.value);
    return;
  }
  openPicker(e, rowIndex, pos);
}

function openPicker(e, rowIndex, pos) {
  const row = rows.value[rowIndex];
  const existing = row.chords.find((c) => c.pos === pos)?.chord || "";
  const lane = e.currentTarget.closest("[data-row]").querySelector("[data-lane]").getBoundingClientRect();
  const vw = window.innerWidth;
  narrow.value = vw < 640;
  picker.value = {
    row: rowIndex,
    pos,
    existing,
    left: Math.min(Math.max(8, e.clientX - 24), vw - 296),
    top: lane.bottom + 4,
    ...wordAt(row.text, pos),
  };
  pickerInput.value = existing;
  // Phones: don't pop the keyboard; the chord buttons are the main way in.
  if (!narrow.value) nextTick(() => pickerInputEl.value?.focus({ preventScroll: true }));
}

function pick(chord) {
  const p = picker.value;
  if (!p) return;
  setChord(p.row, p.pos, (chord || "").trim());
  picker.value = null;
}

function onHover(e, rowIndex) {
  if (drag.value) return;
  hover.value = { row: rowIndex, pos: posFromEvent(e) };
}

function onChipDown(e, rowIndex, c) {
  e.stopPropagation();
  e.currentTarget.setPointerCapture?.(e.pointerId);
  drag.value = { row: rowIndex, from: c.pos, pos: c.pos, startX: e.clientX, moved: false, chord: c.chord };
}
function onChipMove(e) {
  const d = drag.value;
  if (!d) return;
  const delta = Math.round((e.clientX - d.startX) / chWidth());
  if (Math.abs(e.clientX - d.startX) > 4) d.moved = true;
  d.pos = Math.max(0, d.from + delta);
}
function onChipUp(e, rowIndex, c) {
  const d = drag.value;
  drag.value = null;
  if (!d) return;
  if (d.moved && d.pos !== d.from) {
    moveChord(rowIndex, d.from, d.pos);
    return;
  }
  if (d.moved) return;
  if (armed.value) {
    setChord(rowIndex, c.pos, armed.value);
    return;
  }
  openPicker(e, rowIndex, c.pos);
}

function arm(chord) {
  armed.value = armed.value === chord ? null : chord;
  picker.value = null;
}
function armCustom() {
  const c = customChord.value.trim();
  if (c) armed.value = c;
  customChord.value = "";
}

function onKey(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !e.shiftKey) {
    if (e.target.tagName === "INPUT" && e.target.value) return;
    e.preventDefault();
    undo();
  } else if (e.key === "Escape") {
    if (picker.value) picker.value = null;
    else armed.value = null;
  }
}

// The picker is fixed-positioned; close it when the page scrolls under it.
function closeOnScroll() {
  if (picker.value && !narrow.value) picker.value = null;
}
// Keep the palette visible below the page's sticky header while scrolling.
const stickyTop = ref(0);
onMounted(() => {
  window.addEventListener("scroll", closeOnScroll, true);
  const header = root.value?.closest("#main-scroll-area")?.querySelector(".sticky.top-0");
  stickyTop.value = header ? header.offsetHeight : 0;
});
onBeforeUnmount(() => window.removeEventListener("scroll", closeOnScroll, true));

// Chords too close to fit side by side stack upward into extra tiers, so
// none hide each other. Returns { "pos": tier } and the tier count.
function tiers(row, rowIndex) {
  const placed = row.chords
    .map((c) => ({ pos: chipPos(rowIndex, c), key: c.pos, w: c.chord.length + 1 }))
    .sort((a, b) => a.pos - b.pos);
  const ends = []; // per tier: column where the last chip ends
  const out = {};
  for (const p of placed) {
    let t = ends.findIndex((end) => p.pos >= end);
    if (t === -1) t = ends.length;
    ends[t] = p.pos + p.w;
    out[p.key] = t;
  }
  return { of: out, count: Math.max(1, ends.length) };
}

function chipPos(rowIndex, c) {
  const d = drag.value;
  return d && d.row === rowIndex && d.from === c.pos ? d.pos : c.pos;
}
</script>

<template>
  <div ref="root" class="relative outline-none" tabindex="-1" @keydown="onKey">
    <!-- Palette -->
    <div class="sticky z-[6] bg-white/95 backdrop-blur pb-2 pt-1 -mx-1 px-1" :style="{ top: stickyTop + 'px' }">
      <div class="flex flex-wrap items-center gap-1.5">
        <button
          v-for="c in palette" :key="c" type="button"
          class="px-2.5 py-1.5 text-xs font-bold font-mono rounded-lg ring-1 transition"
          :class="armed === c ? 'bg-rose-600 text-white ring-rose-600 shadow' : 'bg-rose-50 text-rose-700 ring-rose-200 hover:bg-rose-100'"
          :aria-pressed="armed === c"
          @click="arm(c)"
        >{{ c }}</button>
        <input
          v-model="customChord"
          placeholder="Other…"
          aria-label="Other chord"
          class="w-20 px-2 py-1.5 text-xs font-mono bg-ink-50 border border-ink-200 rounded-lg outline-none focus:border-rose-500"
          @keydown.enter.prevent="armCustom"
        />
        <button
          v-if="armed && !palette.includes(armed)" type="button"
          class="px-2.5 py-1.5 text-xs font-bold font-mono rounded-lg bg-rose-600 text-white"
          @click="armed = null"
        >{{ armed }} ✕</button>
        <div class="flex-1" />
        <button
          type="button"
          class="px-2.5 py-1.5 text-xs font-bold rounded-lg ring-1 ring-ink-200 text-ink-600 hover:bg-ink-50 disabled:opacity-30"
          :disabled="!history.length"
          title="Undo (Ctrl+Z)"
          @click="undo"
        >↶ Undo</button>
      </div>
      <p class="mt-1.5 text-[11px]" :class="armed ? 'text-rose-700 font-semibold' : 'text-ink-500'">
        <template v-if="armed">Tap above a word to place <b class="font-mono">{{ armed }}</b>. Tap {{ armed }} again (or Esc) to stop.</template>
        <template v-else>Tap above any word to add a chord, or pick a chord first to place it quickly. Drag a chord to move it.</template>
      </p>
    </div>

    <!-- Lines -->
    <div class="chord-grid overflow-x-auto rounded-xl ring-1 ring-ink-100 bg-[#faf8f4] px-4 py-3" @mouseleave="hover = null">
      <span ref="probe" class="absolute invisible pointer-events-none" style="width: 10ch; left: 0; top: 0" aria-hidden="true" />
      <div v-if="!rows.length || (rows.length === 1 && rows[0].type === 'blank')" class="py-6 text-center text-xs text-ink-400 font-sans">
        No lyrics yet. Switch to "Edit text" to type or paste them.
      </div>

      <template v-for="(row, i) in rows" :key="i">
        <div v-if="row.type === 'blank'" class="h-4" />

        <div v-else-if="row.type === 'directive'" class="font-sans text-[10px] font-black uppercase tracking-[0.18em] text-rose-700 mt-2 mb-0.5">
          {{ row.label }}
        </div>

        <div v-else data-row class="relative group">
          <div data-grid class="relative" :style="{ width: rowWidth(row) + 'ch' }">
            <!-- chord lane -->
            <div
              data-lane
              class="relative cursor-pointer rounded hover:bg-rose-50/70"
              :style="{ height: tiers(row, i).count * 1.55 + 'em' }"
              @click="onGridClick($event, i)"
              @mousemove="onHover($event, i)"
            >
              <span
                v-if="hover && hover.row === i && !drag && !row.chords.some((c) => c.pos === hover.pos)"
                class="absolute top-0 h-full flex items-end pointer-events-none text-rose-400/80 font-bold"
                :style="{ left: hover.pos + 'ch' }"
              >{{ armed || "+" }}</span>
              <span
                v-for="c in row.chords" :key="c.pos"
                class="group/chip absolute -ml-[3px]"
                :class="drag && drag.row === i && drag.from === c.pos ? 'z-10' : 'hover:z-10'"
                :style="{ left: chipPos(i, c) + 'ch', bottom: tiers(row, i).of[c.pos] * 1.55 + 'em' }"
              >
                <button
                  type="button"
                  class="chip block px-[3px] rounded-md font-bold leading-[1.35] touch-none select-none"
                  :class="drag && drag.row === i && drag.from === c.pos ? 'bg-rose-600 text-white shadow-lg' : 'text-rose-700 bg-rose-100/80 group-hover/chip:bg-rose-200'"
                  :aria-label="`Chord ${c.chord}. Tap to change, drag to move.`"
                  @pointerdown="onChipDown($event, i, c)"
                  @pointermove="onChipMove"
                  @pointerup="onChipUp($event, i, c)"
                  @pointercancel="drag = null"
                  @click.stop.prevent
                >{{ c.chord }}</button>
                <!-- Remove: shows on hover (desktop); on touch, tap the chord → Remove -->
                <button
                  v-if="!drag"
                  type="button"
                  class="remove-x absolute -top-2 -right-2 w-4 h-4 rounded-full bg-ink-800 text-white font-sans text-[10px] leading-none flex items-center justify-center shadow opacity-0 group-hover/chip:opacity-100 focus:opacity-100 hover:bg-rose-700 transition-opacity"
                  :aria-label="`Remove ${c.chord}`"
                  title="Remove chord"
                  @pointerdown.stop
                  @click.stop="setChord(i, c.pos, '')"
                >✕</button>
              </span>
            </div>
            <!-- lyric -->
            <div
              class="whitespace-pre leading-[1.5] text-ink-900 cursor-pointer"
              @click="onGridClick($event, i)"
              @mousemove="onHover($event, i)"
            >{{ row.text || " " }}</div>
          </div>
          <button
            v-if="canAttach(i)" type="button"
            class="absolute right-0 top-0 font-sans px-2 py-0.5 text-[10px] font-bold rounded-md bg-amber-100 text-amber-900 hover:bg-amber-200"
            @click="attachBelow(i)"
          >↓ Attach to the line below</button>
        </div>
      </template>
    </div>

    <!-- Chord picker -->
    <Teleport to="body">
      <div v-if="picker" class="fixed inset-0 z-[60]" @click="picker = null" />
      <div
        v-if="picker"
        class="fixed z-[61] bg-white shadow-2xl ring-1 ring-ink-200 p-3 space-y-2.5"
        :class="narrow ? 'inset-x-0 bottom-0 rounded-t-2xl pb-6' : 'w-72 rounded-xl'"
        :style="narrow ? {} : { left: picker.left + 'px', top: picker.top + 'px' }"
        @keydown.esc="picker = null"
      >
        <div class="flex items-center justify-between">
          <div class="text-[11px] text-ink-500">
            <template v-if="picker.word">Chord over <b class="text-ink-900">“{{ picker.letter }}”</b> in <b class="text-ink-900">{{ picker.word }}</b></template>
            <template v-else>Chord at this spot</template>
          </div>
          <button class="text-ink-400 hover:text-ink-700 text-sm" aria-label="Close" @click="picker = null">✕</button>
        </div>
        <div class="flex flex-wrap gap-1.5">
          <button
            v-for="c in palette" :key="c" type="button"
            class="px-2.5 py-1.5 text-xs font-bold font-mono rounded-lg ring-1"
            :class="picker.existing === c ? 'bg-rose-600 text-white ring-rose-600' : 'bg-rose-50 text-rose-700 ring-rose-200 hover:bg-rose-100'"
            @click="pick(c)"
          >{{ c }}</button>
        </div>
        <form class="flex gap-2" @submit.prevent="pick(pickerInput)">
          <input
            ref="pickerInputEl"
            v-model="pickerInput"
            placeholder="Type a chord, e.g. Cmaj7 or D/F#"
            class="flex-1 min-w-0 px-2.5 py-1.5 text-sm font-mono bg-ink-50 border border-ink-200 rounded-lg outline-none focus:bg-white focus:border-rose-500"
          />
          <button type="submit" class="px-3 py-1.5 text-xs font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700 disabled:bg-ink-300" :disabled="!pickerInput.trim()">Set</button>
        </form>
        <button v-if="picker.existing" type="button" class="text-[11px] font-bold text-rose-700 hover:underline" @click="pick('')">Remove {{ picker.existing }}</button>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.chord-grid {
  font-family: ui-monospace, "SFMono-Regular", Menlo, Consolas, "Liberation Mono", monospace;
  font-size: 15px;
  position: relative;
}
.chip {
  font-family: inherit;
}
/* No hover on touch screens: keep the × hidden there (the picker has Remove). */
@media (hover: none) {
  .remove-x { display: none; }
}
</style>
