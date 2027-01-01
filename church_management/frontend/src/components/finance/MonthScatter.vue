<script setup>
/** Every fully recorded month: given across, spent up. Above the line, more was spent than given. */
import { computed, ref } from "vue";
import { useElementSize } from "@vueuse/core";
import { Delaunay, max, min, scaleLinear } from "d3";
import { MONTHS, peso, short } from "./money";

const props = defineProps({ dots: { type: Array, required: true }, year: { type: Number, required: true } });
const box = ref(null), on = ref(null);
const { width } = useElementSize(box);
const H = 380, M = { t: 12, r: 14, b: 44, l: 54 };
const domain = computed(() => {
  const all = props.dots.flatMap((d) => [d.collections, d.disbursements]);
  return [Math.floor((min(all) * 0.9) / 25000) * 25000, Math.ceil((max(all) * 1.04) / 25000) * 25000];
});
const x = computed(() => scaleLinear(domain.value, [M.l, width.value - M.r]));
const y = computed(() => scaleLinear(domain.value, [H - M.b, M.t]));
const ticks = computed(() => x.value.ticks(width.value < 480 ? 4 : 6));
const near = computed(() => Delaunay.from(props.dots, (d) => x.value(d.collections), (d) => y.value(d.disbursements)));
const older = computed(() => [...new Set(props.dots.map((d) => d.year))].filter((v) => v !== props.year));
const ordered = computed(() => [...props.dots].sort((a, b) => (a.year === props.year) - (b.year === props.year)));
function point(e) {
  const r = box.value.getBoundingClientRect();
  on.value = props.dots[near.value.find(e.clientX - r.left, e.clientY - r.top)];
}
const tip = computed(() => {
  if (!on.value) return null;
  const px = x.value(on.value.collections), top = Math.max(0, y.value(on.value.disbursements) - 40);
  return px > width.value / 2 ? { right: width.value - px + 14 + "px", top: top + "px" } : { left: px + 14 + "px", top: top + "px" };
});
</script>

<template>
  <div>
    <div class="flex flex-wrap gap-x-5 gap-y-1 text-[15px]">
      <span class="inline-flex items-center gap-2"><i class="h-3 w-3 rounded-full bg-[#1f6feb]" />{{ year }}</span>
      <span v-if="older.length" class="inline-flex items-center gap-2"><i class="h-3 w-3 rounded-full border-2 border-[#6d8198] bg-white" />{{ older.join(", ") }}</span>
      <span class="inline-flex items-center gap-2"><i class="h-3 w-3 rounded-sm bg-[#fbe6db]" />Spent more than was given</span>
    </div>
    <div ref="box" class="relative mt-2 touch-pan-y" @pointermove="point" @pointerdown="point" @pointerleave="on = null">
      <svg v-if="width && dots.length" :width="width" :height="H" class="block" role="img" :aria-label="`${dots.length} months by amount given and spent. The figures are in the month by month table.`">
        <path :d="`M${x(domain[0])} ${y(domain[0])}L${x(domain[1])} ${y(domain[1])}L${x(domain[0])} ${y(domain[1])}Z`" fill="#fbe6db" opacity="0.65" />
        <g v-for="t in ticks" :key="t" font-size="13" fill="#4d6074">
          <line :x1="M.l" :x2="width - M.r" :y1="y(t)" :y2="y(t)" stroke="#d5dee8" /><text :x="M.l - 8" :y="y(t) + 4" text-anchor="end">{{ short(t) }}</text>
          <text :x="x(t)" :y="H - M.b + 18" text-anchor="middle">{{ short(t) }}</text>
        </g>
        <line :x1="x(domain[0])" :y1="y(domain[0])" :x2="x(domain[1])" :y2="y(domain[1])" stroke="#0a3f78" stroke-width="1.5" />
        <text :x="width - M.r" :y="H - 6" text-anchor="end" font-size="14" fill="#10243a">Given in the month →</text>
        <text :x="M.l + 8" :y="M.t + 14" font-size="14" fill="#10243a">↑ Spent in the month</text>
        <circle v-for="d in ordered" :key="d.year + '-' + d.month" :cx="x(d.collections)" :cy="y(d.disbursements)" :r="d === on ? 9 : 6.5" :fill="d.year === year ? '#1f6feb' : '#fff'" :stroke="d.year === year ? '#fff' : '#6d8198'" stroke-width="2" class="transition-[r] duration-150" />
      </svg>
      <div v-if="on" class="fr-tip" :style="tip"><b>{{ MONTHS[on.month - 1] }} {{ on.year }}</b><br>Given {{ peso(on.collections) }}<br>Spent {{ peso(on.disbursements) }}</div>
    </div>
  </div>
</template>
