<script setup>
/** Stage lights behind a dark banner: warm for a morning service, violet for an evening one. */
import SceneBackdrop from "@/components/SceneBackdrop.vue";

defineProps({ service: { type: String, default: "Morning" } }); // Morning | Evening
const load = () => import("@/three/stageLights").then((m) => m.stageLights);
</script>

<template>
  <SceneBackdrop :load="load" :data="service">
    <slot />
    <template #tint="{ lit }">
      <div class="absolute inset-0 bg-gradient-to-br from-[#3b0a52]/40 via-[#2a0845]/60 to-[#12042b]/90 transition-opacity duration-1000" :class="lit && service === 'Evening' ? '' : 'opacity-0'" />
    </template>
  </SceneBackdrop>
</template>
