<script setup>
import { computed } from "vue";

const props = defineProps({
  status: { type: String, required: true }, // accepted | assigned | open | declined | filled
  size: { type: String, default: "sm" },
});
const MAP = {
  accepted: { label: "Accepted", cls: "bg-emerald-50 text-emerald-700 ring-emerald-200", dot: "bg-emerald-500" },
  assigned: { label: "Waiting", cls: "bg-amber-50 text-amber-800 ring-amber-200", dot: "bg-amber-500" },
  open: { label: "Open", cls: "bg-rose-50 text-rose-700 ring-rose-200", dot: "bg-rose-500" },
  declined: { label: "Declined", cls: "bg-rose-50 text-rose-700 ring-rose-200", dot: "bg-rose-500" },
  filled: { label: "Filled in", cls: "bg-violet-50 text-violet-700 ring-violet-200", dot: "bg-violet-500" },
};
const s = computed(() => MAP[props.status] || MAP.open);
</script>

<template>
  <span
    class="inline-flex shrink-0 items-center gap-1.5 rounded-full font-semibold ring-1 ring-inset"
    :class="[s.cls, size === 'xs' ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-0.5 text-[11px]']"
  >
    <span class="h-1.5 w-1.5 rounded-full" :class="s.dot" />
    {{ s.label }}
  </span>
</template>
