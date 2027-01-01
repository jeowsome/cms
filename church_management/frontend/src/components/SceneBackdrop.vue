<script setup>
/**
 * Puts a three.js scene behind a dark block. Decoration only: it loads after
 * the page, and people who asked for less motion or data, or whose device can't
 * draw it well, keep what is in the slot. The parent needs `relative
 * overflow-hidden`. Used through StageLights, SunLights, LightBurst, SlotLights.
 */
import { onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = defineProps({
  load: { type: Function, required: true }, // () => Promise of make(data, host), see three/mountScene.js
  data: { type: null, default: null }, // given to the scene, and to its update() on every change
  delay: { type: Number, default: 300 },
});
const emit = defineEmits(["lit"]);
const host = ref(null);
const lit = ref(false);
const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
let stage = null;
let left = false;
let waiting = 0;

async function start() {
  if (left || stage || calm.matches || navigator.connection?.saveData) return;
  try {
    const [{ mountScene }, make] = await Promise.all([import("@/three/mountScene"), props.load()]);
    if (left || stage || calm.matches) return;
    stage = mountScene(host.value, () => make(props.data, host.value), {
      onReady: () => (lit.value = true),
      onGone: () => { stage = null; lit.value = false; },
    });
  } catch {
    lit.value = false; // the plain banner stays
  }
}
function stop() {
  stage?.destroy();
  stage = null;
  lit.value = false;
}
const onCalm = () => (calm.matches ? stop() : start());
watch(() => props.data, (d) => stage?.view.update?.(d));
watch(lit, (on) => emit("lit", on));
onMounted(() => {
  calm.addEventListener("change", onCalm);
  waiting = window.setTimeout(start, props.delay);
});
onBeforeUnmount(() => {
  left = true;
  clearTimeout(waiting);
  calm.removeEventListener("change", onCalm);
  stop();
});
</script>

<template>
  <div class="pointer-events-none absolute inset-0" aria-hidden="true">
    <div class="absolute inset-0 transition-opacity duration-1000" :class="lit ? 'opacity-0' : ''"><slot /></div>
    <slot name="tint" :lit="lit" />
    <!-- screen: the scene adds light to the block instead of covering it -->
    <div ref="host" class="absolute inset-0 mix-blend-screen transition-opacity duration-1000" :class="lit ? '' : 'opacity-0'" />
  </div>
</template>
