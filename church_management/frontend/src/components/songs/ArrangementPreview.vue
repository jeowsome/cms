<script setup>
/**
 * The song laid out in arrangement-note order: one card per pill with that
 * section's lyrics and chords. In the editor (editable) a card can narrow a
 * section to chosen lines ("Ending · Chorus · lines 3–4"), and a cue pill
 * ("Ending") can be linked to a section. v-model:notes is Song.notes.
 */
import { computed, ref } from "vue";
import ChordChart from "@/components/songs/ChordChart.vue";
import { buildArrangement, chartSections, formatNumbers, withLines } from "@/utils/arrangement";
import { lyricsOnly } from "@/utils/chords";

const props = defineProps({
  chart: { type: String, default: "" },
  notes: { type: String, default: "" },
  editable: { type: Boolean, default: false },
});
const emit = defineEmits(["update:notes"]);

const blocks = computed(() => buildArrangement(props.chart, props.notes));
const sectionLabels = computed(() => chartSections(props.chart).map((s) => s.label));

const choosing = ref(-1); // block index whose lines are being chosen
const picked = ref([]); // line numbers ticked in the chooser

function replacePill(index, text) {
  const pills = props.notes.split("\n").map((l) => l.trim()).filter(Boolean);
  pills[index] = text;
  emit("update:notes", pills.join("\n"));
}

function startChoosing(b) {
  choosing.value = b.index;
  picked.value = [...b.numbers];
}
function toggleLine(n) {
  picked.value = picked.value.includes(n) ? picked.value.filter((x) => x !== n) : [...picked.value, n].sort((a, b) => a - b);
}
function applyLines(b) {
  replacePill(b.index, withLines(b.text, b.section, picked.value, b.total));
  choosing.value = -1;
}
function link(b, section) {
  if (!section) return;
  const total = chartSections(props.chart).find((s) => s.label === section)?.lines.length || 0;
  replacePill(b.index, withLines(b.text, section, [], total));
}

function plain(line) {
  return lyricsOnly(line).trim() || "(chords only)";
}
function linesLabel(b) {
  const n = b.numbers;
  if (!b.partial) return "";
  return `${n.length === 1 ? "line" : "lines"} ${formatNumbers(n)} of ${b.total}`;
}
</script>

<template>
  <div class="space-y-3">
    <div v-if="!blocks.length" class="rounded-xl ring-1 ring-ink-100 bg-[#faf8f4] px-5 py-8 text-center text-sm text-ink-500">
      Add arrangement notes (e.g. Chorus, Stanza 1, Instrumental) to see the song in that order.
    </div>

    <div
      v-for="b in blocks" :key="b.index"
      class="rounded-xl overflow-hidden"
      :class="b.section ? 'ring-1 ring-ink-100 bg-[#faf8f4]' : 'border border-dashed border-amber-300 bg-amber-50/60'"
    >
      <div class="px-4 py-2 flex items-center gap-2 border-b" :class="b.section ? 'border-ink-100' : 'border-amber-100'">
        <span class="w-5 h-5 rounded-full bg-white ring-1 ring-ink-200 text-[10px] font-black text-ink-500 flex items-center justify-center shrink-0">{{ b.index + 1 }}</span>
        <span class="text-sm font-bold text-ink-900 truncate flex-1">{{ b.text }}</span>
        <span v-if="b.partial" class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 shrink-0">{{ linesLabel(b) }}</span>
        <span v-if="!b.section" class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 shrink-0">cue</span>
        <template v-if="editable">
          <button
            v-if="b.section && choosing !== b.index"
            type="button"
            class="text-[11px] font-bold text-rose-700 hover:underline shrink-0"
            @click="startChoosing(b)"
          >Choose lines</button>
          <select
            v-if="!b.section && sectionLabels.length"
            class="text-[11px] font-semibold bg-white border border-amber-200 rounded-md px-1.5 py-0.5 text-amber-900 shrink-0"
            :aria-label="`Use lyrics from a section for ${b.text}`"
            @change="link(b, $event.target.value); $event.target.value = ''"
          >
            <option value="">Use lyrics from…</option>
            <option v-for="l in sectionLabels" :key="l" :value="l">{{ l }}</option>
          </select>
        </template>
      </div>

      <!-- Line chooser -->
      <div v-if="choosing === b.index" class="px-4 py-3 bg-white">
        <div class="text-[11px] text-ink-500 mb-2">Tap the lines of <b class="text-ink-800">{{ b.section }}</b> to use here.</div>
        <div class="space-y-1">
          <button
            v-for="(line, k) in b.allLines" :key="k"
            type="button"
            class="w-full flex items-center gap-2 text-left px-2 py-1.5 rounded-lg ring-1 text-sm"
            :class="picked.includes(k + 1) ? 'bg-rose-50 ring-rose-300 text-ink-900' : 'ring-ink-100 text-ink-400 hover:bg-ink-50'"
            :aria-pressed="picked.includes(k + 1)"
            @click="toggleLine(k + 1)"
          >
            <span class="w-4 h-4 rounded ring-1 flex items-center justify-center text-[10px] shrink-0"
                  :class="picked.includes(k + 1) ? 'bg-rose-600 ring-rose-600 text-white' : 'ring-ink-300'">{{ picked.includes(k + 1) ? "✓" : "" }}</span>
            <span class="text-[10px] font-black text-ink-400 w-4">{{ k + 1 }}</span>
            <span class="truncate">{{ plain(line) }}</span>
          </button>
        </div>
        <div class="mt-3 flex items-center justify-between gap-2">
          <button type="button" class="text-[11px] font-semibold text-ink-500 hover:underline" @click="picked = Array.from({ length: b.total }, (_, i) => i + 1)">Whole section</button>
          <div class="flex gap-2">
            <button type="button" class="px-3 py-1.5 text-xs text-ink-500 hover:text-ink-800" @click="choosing = -1">Cancel</button>
            <button type="button" class="px-3 py-1.5 text-xs font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700 disabled:bg-ink-300" :disabled="!picked.length" @click="applyLines(b)">Use these lines</button>
          </div>
        </div>
      </div>

      <div v-else-if="b.section" class="px-4 py-3">
        <ChordChart :chart="b.lines.join('\n')" :font-size="15" />
      </div>
      <div v-else class="px-4 py-2.5 text-[12px] text-amber-900/80">
        No lyrics. Played or spoken as noted<template v-if="editable && sectionLabels.length">, or pick “Use lyrics from…” to show part of a section</template>.
      </div>
    </div>
  </div>
</template>
