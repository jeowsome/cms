<script setup>
/** ‹ December › — one step back or forward. `unit` names it for screen readers. */
defineProps({
  label: { type: [String, Number], required: true },
  unit: { type: String, required: true },
  prevDisabled: { type: Boolean, default: false },
  nextDisabled: { type: Boolean, default: false },
  width: { type: String, default: "min-w-[3rem]" },
});
const emit = defineEmits(["step"]);
const BTN = "w-8 sm:w-9 h-9 flex items-center justify-center rounded-xl text-gray-500 hover:text-gray-900 hover:bg-gray-50 disabled:text-gray-200 disabled:hover:bg-transparent focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500";
</script>

<template>
  <div class="inline-flex items-center rounded-xl bg-white border border-gray-200 shadow-sm" role="group" :aria-label="unit">
    <button type="button" :class="BTN" :disabled="prevDisabled" :aria-label="`Previous ${unit}`" @click="emit('step', -1)">
      <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 19.5L8.25 12l7.5-7.5" /></svg>
    </button>
    <span class="text-center font-bold text-gray-900 text-sm tabular" :class="width" aria-live="polite">{{ label }}</span>
    <button type="button" :class="BTN" :disabled="nextDisabled" :aria-label="`Next ${unit}`" @click="emit('step', 1)">
      <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5" /></svg>
    </button>
  </div>
</template>
