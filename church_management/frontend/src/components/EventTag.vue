<script setup>
import { computed } from "vue";

/** "Regular" (a date made from a GPOA regular activity) or "Special event"
 * (a one-time activity). Planners get `regular_activity`, members `is_regular`. */
const props = defineProps({ activity: { type: Object, required: true } });
const regular = computed(() => !!(props.activity.regular_activity || props.activity.is_regular));
</script>

<template>
  <span class="inline-flex items-center px-1.5 py-px rounded-md text-[10px] font-bold leading-4 whitespace-nowrap align-middle ring-1"
        :class="regular ? 'bg-gray-50 text-gray-500 ring-gray-200' : 'bg-amber-50 text-amber-800 ring-amber-200'">
    {{ regular ? "↻ Regular" : "★ Special event" }}
  </span>
</template>
