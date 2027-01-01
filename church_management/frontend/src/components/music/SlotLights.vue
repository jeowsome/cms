<script setup>
/**
 * A month's lineup as lights: one per slot, a column per service, Sundays from
 * left to right. Open slots drift as faint points; filled ones gather and glow.
 * The numbers are in the text, and a bar shows them where this can't be drawn.
 */
import { computed, ref } from "vue";
import SceneBackdrop from "@/components/SceneBackdrop.vue";

const props = defineProps({ services: { type: Array, required: true } }); // [{ evening, slots: [filled?] }]
const load = () => import("@/three/slotLights").then((m) => m.slotLights);
const lit = ref(false);
const all = computed(() => props.services.flatMap((s) => s.slots));
const filled = computed(() => all.value.filter(Boolean).length);
</script>

<template>
  <div>
    <div class="relative overflow-hidden transition-[height] duration-500 motion-reduce:transition-none" :class="lit ? 'h-36 md:h-40' : 'h-2'">
      <SceneBackdrop :load="load" :data="services" @lit="(v) => (lit = v)">
        <div class="h-2 overflow-hidden rounded-full bg-white/15"><div class="h-full rounded-full bg-amber-300" :style="{ width: `${(100 * filled) / (all.length || 1)}%` }" /></div>
      </SceneBackdrop>
    </div>
    <p class="mt-2 text-[13px] text-stone-300">
      <b class="font-bold text-white">{{ filled }} of {{ all.length }} slots filled</b><template v-if="lit">
        · each light is one slot: <span class="whitespace-nowrap"><span class="mr-1 inline-block h-2 w-2 rounded-full bg-[#ffc46b]" />morning</span>, <span class="whitespace-nowrap"><span class="mr-1 inline-block h-2 w-2 rounded-full bg-[#b08cff]" />evening</span></template>
    </p>
  </div>
</template>
