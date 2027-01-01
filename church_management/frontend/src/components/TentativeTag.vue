<script setup>
/** "Tentative" for a proposed activity: planned, but it may still move. */
defineProps({ activity: { type: Object, required: true } });
</script>

<template>
  <span v-if="activity.status === 'Proposed'" class="inline-flex items-center px-1.5 rounded-md text-[10px] font-bold leading-4 whitespace-nowrap align-middle border border-dashed border-gray-400 bg-white text-gray-600">Tentative</span>
</template>
