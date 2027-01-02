<script setup>
/**
 * Sunbeams with drifting dust, like the ones on the church home page. `light`
 * is a plain { progress, scrolled } the scene reads as it draws: 0-1 down the
 * page, and the scroll position in pixels.
 */
import SceneBackdrop from "@/components/SceneBackdrop.vue";

defineProps({ light: { type: Object, default: null } });
const load = () => import("@/three/sunbeams").then((m) => m.sunbeams);
</script>

<template>
  <SceneBackdrop :load="load" :data="light"><slot /></SceneBackdrop>
</template>
