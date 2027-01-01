<script setup>
/** Giving in the services, a row per year and a cell per month. Darker is more. */
import { computed, ref } from "vue";
import { useElementSize } from "@vueuse/core";
import { extent, interpolateRgbBasis, scaleSequential } from "d3";
import { MONTHS, peso, short } from "./money";

const props = defineProps({ cells: { type: Array, required: true }, season: { type: Object, default: null } });
const box = ref(null), on = ref(null);
const { width } = useElementSize(box);
const years = computed(() => [...new Set(props.cells.map((c) => c.year))]);
const full = computed(() => props.cells.filter((c) => c.state === "full").map((c) => c.amount));
const shade = computed(() => scaleSequential(extent(full.value), interpolateRgbBasis(["#dbe7f5", "#7fb0ea", "#1f6feb", "#0a3f78"])));
const dark = (v) => shade.value(v).match(/\d+/g).slice(0, 3).reduce((s, n, i) => s + n * [0.299, 0.587, 0.114][i], 0) < 150;
const cell = (y, m) => props.cells.find((c) => c.year === y && c.month === m);
const say = (c) => (c.state === "none" ? "not recorded" : peso(c.amount) + (c.state === "part" ? ", partly recorded" : ""));
</script>

<template>
  <div ref="box" @pointerleave="on = null">
    <div class="grid gap-[3px]" style="grid-template-columns: 2.75rem repeat(12, minmax(0, 1fr))" role="table" aria-label="Giving in the services per month">
      <span /><span v-for="n in MONTHS" :key="n" class="text-center text-[13px] text-[#4d6074]">{{ width < 560 ? n[0] : n.slice(0, 3) }}</span>
      <template v-for="y in years" :key="y">
        <b class="self-center text-[15px]">{{ y }}</b>
        <button v-for="m in 12" :key="m" type="button" class="h-10 min-w-0 rounded text-[13px] tabular-nums outline-offset-2"
                :style="cell(y, m).state === 'full' ? { background: shade(cell(y, m).amount), color: dark(cell(y, m).amount) ? '#fff' : '#10243a' } : { background: '#fff', border: '1.5px dashed #b9c7d6', color: '#4d6074' }"
                :aria-label="`${MONTHS[m - 1]} ${y}: ${say(cell(y, m))}`" @pointerenter="on = cell(y, m)" @focus="on = cell(y, m)" @click="on = cell(y, m)">{{ width < 560 || cell(y, m).state === "none" ? "" : short(cell(y, m).amount) }}</button>
      </template>
      <template v-if="season">
        <span class="self-center text-[13px] leading-tight text-[#4d6074]">Usual</span>
        <span v-for="(l, m) in season.level" :key="'s' + m" class="flex h-14 items-end justify-center rounded bg-[#eef4fb]" :title="`${MONTHS[m]}: ${Math.round(l * 100)}% of an average month`"><i class="w-full rounded" :style="{ height: (l / Math.max(...season.level)) * 100 + '%', background: l < 0.9 ? '#e0672a' : '#1f6feb' }" /></span>
      </template>
    </div>
    <p class="mt-2 min-h-[1.5rem]" aria-live="polite">
      <template v-if="on"><b>{{ MONTHS[on.month - 1] }} {{ on.year }}</b>: {{ say(on) }}</template>
      <span v-else class="fr-mute">Darker is more. A dashed month is missing records.<template v-if="season"> The bottom row is the usual month over {{ season.years.length }} complete years; orange is more than 10% below average.</template></span>
    </p>
  </div>
</template>
