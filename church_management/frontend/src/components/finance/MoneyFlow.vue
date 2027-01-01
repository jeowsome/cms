<script setup>
/** Giving → fund → what it was used for, as a D3 Sankey. Widths are amounts. */
import { computed, ref } from "vue";
import { useElementSize } from "@vueuse/core";
import { sankey, sankeyJustify, sankeyLinkHorizontal } from "d3-sankey";
import { peso, plain } from "./money";

const props = defineProps({ links: { type: Array, required: true }, total: { type: Number, required: true } });
const COLOUR = { All: "#1f6feb", General: "#1f6feb", Mission: "#e0672a", Benevolence: "#0e8f7e", "White Gift": "#d9a900" };
const KEEP = 7; // smaller uses are added up, or their names would not fit
const box = ref(null), on = ref(null);
const { width } = useElementSize(box);
const W = computed(() => Math.max(700, width.value)), H = 560;

const graph = computed(() => {
  const uses = {};
  props.links.forEach(([, to, v]) => { if (to.startsWith("out:") && to !== "out:Left") uses[to] = (uses[to] || 0) + v; });
  const kept = new Set(Object.entries(uses).sort((a, b) => b[1] - a[1]).slice(0, KEEP).map(([k]) => k));
  const sums = {};
  props.links.forEach(([from, to, v]) => {
    const end = to.startsWith("out:") && to !== "out:Left" && !kept.has(to) ? "out:Everything else" : to;
    sums[from + "|" + end] = (sums[from + "|" + end] || 0) + v;
  });
  const links = Object.entries(sums).map(([k, value]) => { const [source, target] = k.split("|"); return { source, target, value, fund: (source.startsWith("fund:") ? source : target).slice(5) }; });
  const nodes = [...new Set(links.flatMap((l) => [l.source, l.target]))].map((id) => ({ id, side: id.split(":")[0], name: id.slice(id.indexOf(":") + 1) }));
  const last = (n) => (n.id === "out:Left" ? 2 : n.id === "out:Everything else" ? 1 : 0);
  return sankey().nodeId((n) => n.id).nodeAlign(sankeyJustify).nodeWidth(14).nodePadding(17)
    .nodeSort((a, b) => (a.side === "fund" ? Object.keys(COLOUR).indexOf(a.name) - Object.keys(COLOUR).indexOf(b.name) : last(a) - last(b) || b.value - a.value))
    .extent([[2, 26], [W.value - 2, H - 8]])({ nodes, links });
});
const path = sankeyLinkHorizontal();
const lit = (l) => !on.value || l.source.id === on.value || l.target.id === on.value;
const fill = (n) => (n.side === "fund" ? COLOUR[n.name] : n.id === "out:Left" ? "#ffe11a" : "#0a3f78");
const text = (n) => `${n.side === "fund" ? (n.name === "All" ? "All the money" : n.name + " Fund") : plain(n.name)}`;
const picked = computed(() => graph.value.nodes.find((n) => n.id === on.value));
</script>

<template>
  <div>
    <p class="fr-mute sm:hidden">Swipe the chart sideways to follow the money.</p>
    <div ref="box" class="overflow-x-auto" tabindex="0" role="region" aria-label="Where the money came from and where it went">
      <svg :width="W" :height="H" class="block" @pointerleave="on = null">
        <text v-for="(t, i) in ['Came from', links.some((l) => l[1] === 'fund:All') ? 'Total' : 'Fund', 'Went to']" :key="t" :x="[2, W / 2, W - 2][i]" y="13" :text-anchor="['start', 'middle', 'end'][i]" font-size="14" fill="#4d6074">{{ t }}</text>
        <path v-for="l in graph.links" :key="l.source.id + l.target.id" :d="path(l)" fill="none" :stroke="COLOUR[l.fund]" :stroke-width="Math.max(1, l.width)" :stroke-opacity="lit(l) ? (on ? 0.55 : 0.32) : 0.08" class="transition-[stroke-opacity] duration-200">
          <title>{{ text(l.source) }} to {{ text(l.target) }}: {{ peso(l.value) }}</title>
        </path>
        <g v-for="n in graph.nodes" :key="n.id" tabindex="0" role="img" :aria-label="`${text(n)}: ${peso(n.value)}`" class="cursor-pointer outline-none" @pointerenter="on = n.id" @pointerdown="on = n.id" @focus="on = n.id" @blur="on = null">
          <rect :x="n.x0 - 6" :y="n.y0 - 8" :width="26" :height="n.y1 - n.y0 + 16" fill="transparent" />
          <rect :x="n.x0" :y="n.y0" :width="n.x1 - n.x0" :height="Math.max(2, n.y1 - n.y0)" rx="3" :fill="fill(n)" :stroke="n.id === 'out:Left' ? '#b89600' : 'none'" />
          <text :x="n.side === 'out' ? n.x0 - 8 : n.x1 + 8" :y="(n.y0 + n.y1) / 2" dy="0.35em" :text-anchor="n.side === 'out' ? 'end' : 'start'" font-size="14" fill="#10243a" paint-order="stroke" stroke="#fff" stroke-width="4" stroke-linejoin="round" :opacity="!on || n.id === on ? 1 : 0.75">
            <tspan font-weight="600">{{ text(n) }}</tspan><tspan dx="6" class="tabular-nums">{{ peso(n.value) }}</tspan>
          </text>
        </g>
      </svg>
    </div>
    <p class="min-h-[3rem] sm:min-h-[1.5rem]" aria-live="polite">
      <template v-if="picked"><b>{{ text(picked) }}</b>: {{ peso(picked.value) }}, ₱{{ ((picked.value / total) * 100).toFixed(picked.value / total < 0.1 ? 1 : 0) }} of every ₱100.</template>
      <span v-else class="fr-mute">Point at or tap a name to follow its money.</span>
    </p>
  </div>
</template>
