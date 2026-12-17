<script setup>
/**
 * Renders a ChordPro chart with chords above the lyrics.
 *   mode "chords" — full chord symbols (keyboard, guitar)
 *   mode "bass"   — only the note the bass plays (slash bass or root)
 *   mode "lyrics" — no chords (singers / projection)
 * `semitones` and `flats` are already resolved by the caller (key + capo).
 */
import { computed } from "vue";
import { parseChart, lineWords, transposeChord, bassNote } from "@/utils/chords";

const props = defineProps({
  chart: { type: String, default: "" },
  semitones: { type: Number, default: 0 },
  flats: { type: Boolean, default: false },
  mode: { type: String, default: "chords" },
  fontSize: { type: Number, default: 18 },
  dark: { type: Boolean, default: false },
  columns: { type: Boolean, default: false },
});

function showChord(chord) {
  if (!chord) return "";
  if (props.mode === "bass") return bassNote(chord, props.semitones, props.flats);
  return transposeChord(chord, props.semitones, props.flats);
}

// Paragraphs (split on blank lines) so two-column layout never breaks a verse.
const paragraphs = computed(() => {
  const out = [[]];
  for (const line of parseChart(props.chart)) {
    if (line.type === "empty") {
      if (out[out.length - 1].length) out.push([]);
      continue;
    }
    if (line.type === "line" && props.mode === "lyrics" && line.chordsOnly) continue;
    if (line.type === "line") {
      line.words = lineWords(line.segments);
    }
    out[out.length - 1].push(line);
  }
  return out.filter((p) => p.length);
});
</script>

<template>
  <div
    class="chord-chart"
    :class="[dark ? 'text-ink-50' : 'text-ink-900', columns ? 'md:columns-2 md:gap-12' : '']"
    :style="{ fontSize: fontSize + 'px' }"
  >
    <div v-if="!paragraphs.length" class="text-[0.8em] italic" :class="dark ? 'text-ink-400' : 'text-ink-400'">
      No lyrics or chords yet.
    </div>
    <div v-for="(para, pi) in paragraphs" :key="pi" class="break-inside-avoid mb-[1.1em]">
      <template v-for="(line, li) in para" :key="li">
        <div
          v-if="line.type === 'section'"
          class="text-[0.62em] font-black uppercase tracking-[0.18em] mt-[0.3em] mb-[0.35em]"
          :class="dark ? 'text-rose-300' : 'text-rose-700'"
        >{{ line.text }}</div>

        <div v-else-if="!line.hasChords || mode === 'lyrics'" class="leading-[1.45] whitespace-pre-wrap">{{
          line.segments.map((s) => s.text).join("").replace(/^\s+/, "") || " "
        }}</div>

        <div v-else-if="line.chordsOnly" class="flex flex-wrap items-baseline gap-x-[0.9em] leading-[1.6] mb-[0.15em]">
          <template v-for="(seg, si) in line.segments" :key="si">
            <span v-if="seg.chord" class="chord font-bold text-[0.86em]" :class="dark ? 'text-amber-300' : 'text-rose-600'">{{ showChord(seg.chord) }}</span>
            <span v-if="seg.text.trim()" class="text-[0.75em]" :class="dark ? 'text-ink-300' : 'text-ink-500'">{{ seg.text.trim() }}</span>
          </template>
        </div>

        <div v-else class="flex flex-wrap items-end leading-[1.25] mb-[0.15em]">
          <span v-for="(word, wi) in line.words" :key="wi" class="inline-flex whitespace-nowrap">
            <span v-for="(piece, k) in word" :key="k" class="inline-flex flex-col">
              <span
                class="chord font-bold pr-[0.45em] text-[0.86em] min-h-[1.25em]"
                :class="dark ? 'text-amber-300' : 'text-rose-600'"
              >{{ showChord(piece.chord) || " " }}</span>
              <span class="whitespace-pre">{{ piece.text || " " }}</span>
            </span>
          </span>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.chord-chart {
  font-family: "Plus Jakarta Sans", ui-sans-serif, system-ui, sans-serif;
  font-variant-ligatures: none;
}
.chord {
  font-family: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  letter-spacing: -0.01em;
}
</style>
