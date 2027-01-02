<script setup>
/** ‹ December › — one step back or forward. `unit` names it for screen readers. */
defineProps({
  label: { type: [String, Number], required: true },
  unit: { type: String, required: true },
  prevDisabled: { type: Boolean, default: false },
  nextDisabled: { type: Boolean, default: false },
  width: { type: String, default: "min-w-[3rem]" },
  compact: { type: Boolean, default: false }, // phones: short names, narrow arrows
});
const emit = defineEmits(["step"]);
const BTN = "h-9 flex items-center justify-center rounded-xl text-gray-500 hover:text-gray-900 hover:bg-gray-50 disabled:text-gray-200 disabled:hover:bg-transparent focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500";
</script>

<template>
  <div class="inline-flex shrink-0 items-center rounded-xl bg-white border border-gray-200 shadow-sm" role="group" :aria-label="unit">
    <button type="button" :class="[BTN, compact ? 'w-6 min-[350px]:w-7 min-[380px]:w-8 md:w-9' : 'w-8 sm:w-9']" :disabled="prevDisabled" :aria-label="`Previous ${unit}`" @click="emit('step', -1)">
      <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M15.75 19.5L8.25 12l7.5-7.5" /></svg>
    </button>
    <span class="text-center font-bold text-gray-900 text-sm tabular" :class="width" aria-live="polite"><template v-if="compact"><span class="md:hidden" aria-hidden="true">{{ String(label).slice(0, unit === "month" ? 3 : 4) }}</span><span class="sr-only md:not-sr-only">{{ label }}</span></template><template v-else>{{ label }}</template></span>
    <button type="button" :class="[BTN, compact ? 'w-6 min-[350px]:w-7 min-[380px]:w-8 md:w-9' : 'w-8 sm:w-9']" :disabled="nextDisabled" :aria-label="`Next ${unit}`" @click="emit('step', 1)">
      <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M8.25 4.5l7.5 7.5-7.5 7.5" /></svg>
    </button>
  </div>
</template>
