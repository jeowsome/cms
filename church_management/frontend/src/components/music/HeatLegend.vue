<script setup>
/** Key for the "last 12 services" strip (HeatStrip). */
const ITEMS = [
  { label: "Served morning", cls: "bg-emerald-500" },
  { label: "Served evening", cls: "bg-emerald-800" },
  { label: "Rested or missed", cls: "bg-stone-200" },
];
</script>

<template>
  <span class="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-medium text-stone-500">
    <span v-for="i in ITEMS" :key="i.label" class="inline-flex items-center gap-1.5">
      <span class="h-2.5 w-2.5 rounded-[3px]" :class="i.cls" aria-hidden="true" />{{ i.label }}
    </span>
  </span>
</template>
