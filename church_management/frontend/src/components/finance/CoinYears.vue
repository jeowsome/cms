<script setup>
/**
 * Every year as two stacks of coins, drawn with three.js. Until it has loaded,
 * and on devices that can't draw it, the same stacks are plain bars (D3).
 */
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { scaleBand, scaleLinear } from "d3";
import { useElementSize } from "@vueuse/core";
import { peso } from "./money";

const props = defineProps({ rows: { type: Array, required: true }, year: { type: Number, default: null } });
const emit = defineEmits(["pick"]);
const box = ref(null), host = ref(null), lit = ref(false), picked = ref(null);
const { width } = useElementSize(box);
const narrow = matchMedia("(max-width: 640px)").matches, H = narrow ? 210 : 300;
const shown = computed(() => picked.value || (props.rows.some((r) => r.year === props.year) ? props.year : props.rows.at(-1)?.year));
const row = computed(() => props.rows.find((r) => r.year === shown.value));
const x = computed(() => scaleBand(props.rows.map((r) => r.year), [0, width.value]).paddingInner(0.28).paddingOuter(0.1));
const y = computed(() => scaleLinear([0, Math.max(1, ...props.rows.flatMap((r) => [r.collected, r.spent]))], [H - 30, 12]));

let stage = null, left = false;
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
onMounted(async () => {
  if (navigator.connection?.saveData) return;
  try {
    const [{ mountScene }, { coinYears }] = await Promise.all([import("@/three/mountScene"), import("@/three/coinYears"), document.fonts?.load?.("700 66px 'Outfit Variable'")]);
    if (left) return;
    stage = mountScene(host.value, () => coinYears({ rows: props.rows, year: shown.value, narrow }), {
      antialias: true, still: calm.matches, onReady: () => (lit.value = true), onGone: () => { stage = null; lit.value = false; },
    });
  } catch {
    lit.value = false; // the bars stay
  }
});
onBeforeUnmount(() => { left = true; stage?.view.dispose(); stage?.destroy(); });
watch(shown, (year) => stage?.view.update({ year }));
function point(e) {
  const r = box.value.getBoundingClientRect(), share = (e.clientX - r.left) / r.width;
  picked.value = stage ? stage.view.yearAt(share) : props.rows[Math.min(props.rows.length - 1, Math.max(0, Math.floor(share * props.rows.length)))].year;
}
</script>

<template>
  <figure class="m-0">
    <div ref="box" class="relative cursor-pointer" :style="{ height: H + 'px' }" @pointermove="point" @pointerdown="point" @pointerleave="picked = null" @click="emit('pick', shown)">
      <svg v-if="width" :width="width" :height="H" class="absolute inset-0 transition-opacity duration-700" :class="lit ? 'opacity-0' : ''" aria-hidden="true">
        <g v-for="r in rows" :key="r.year" :opacity="r.year === shown ? 1 : 0.6">
          <rect v-for="(k, i) in ['collected', 'spent']" :key="k" :x="x(r.year) + (i * x.bandwidth()) / 2 + i" :y="y(r[k])" :width="x.bandwidth() / 2 - 2" :height="H - 30 - y(r[k])" rx="3" :fill="i ? '#7fb2ea' : '#ffd21a'" />
          <text :x="x(r.year) + x.bandwidth() / 2" :y="H - 8" text-anchor="middle" font-size="14" font-weight="600" fill="#fff">{{ narrow ? "’" + String(r.year).slice(2) : r.year }}</text>
        </g>
      </svg>
      <div ref="host" class="absolute inset-0 transition-opacity duration-700" :class="lit ? '' : 'opacity-0'" aria-hidden="true" />
    </div>
    <figcaption class="mt-2 flex flex-wrap items-baseline gap-x-6 gap-y-1 text-[15px]">
      <b class="fr-head text-2xl">{{ row?.year }}</b>
      <span class="inline-flex items-center gap-2"><i class="h-3 w-3 rounded-full bg-[#ffd21a]" />Collected <b class="tabular-nums">{{ peso(row?.collected) }}</b></span>
      <span class="inline-flex items-center gap-2"><i class="h-3 w-3 rounded-full bg-[#7fb2ea]" />Spent <b class="tabular-nums">{{ peso(row?.spent) }}</b></span>
      <span class="text-white/75">{{ row?.source ? "As printed" : "From this system" }}, White Gift included. One coin is ₱50,000. Choose a stack to open its year.</span>
    </figcaption>
  </figure>
</template>
