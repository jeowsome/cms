<script setup>
/** One burst of light from the `[data-burst]` element beside it, then a few sparks that linger. */
import SceneBackdrop from "@/components/SceneBackdrop.vue";

const load = () => import("@/three/lightBurst").then((m) => m.lightBurst);
</script>

<template>
  <SceneBackdrop :load="load" :delay="0" />
</template>
