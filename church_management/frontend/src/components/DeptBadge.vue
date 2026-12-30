<script setup>
import { deptColor, deptShort } from "@/utils/calendar";

/** Short, coloured department label ("YP", "Ladies") for calendar entries. */
defineProps({ department: { type: String, default: "" } });
</script>

<template>
  <span v-if="department" class="inline-flex items-center px-1.5 py-px rounded-md text-[10px] font-bold leading-4 ring-1 whitespace-nowrap align-middle"
        :class="deptColor(department).chip" :title="department">{{ deptShort(department) }}</span>
</template>
