<script setup>
import { computed } from "vue";

const props = defineProps({ status: { type: String, required: true } });
const cls = computed(() => ({
  Completed: "bg-green-50 text-green-700",
  "In Progress": "bg-blue-50 text-blue-700",
}[props.status] || "bg-gray-100 text-gray-600"));
</script>

<template>
  <span class="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold" :class="cls">{{ status }}</span>
</template>
