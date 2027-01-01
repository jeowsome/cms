<script setup>
/** Sunbeams with drifting dust, like the ones on the church home page. */
import SceneBackdrop from "@/components/SceneBackdrop.vue";

const load = () => import("@/three/sunbeams").then((m) => m.sunbeams);
</script>

<template>
  <SceneBackdrop :load="load"><slot /></SceneBackdrop>
</template>
