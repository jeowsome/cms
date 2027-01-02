<script setup>
/** Phones: what doesn't fit in the one-row toolbar (today, holidays, departments). */
import {
  DropdownMenuCheckboxItem, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuPortal,
  DropdownMenuRoot, DropdownMenuSeparator, DropdownMenuTrigger,
} from "reka-ui";

const departments = defineModel("departments", { type: Array, required: true });
const holidays = defineModel("holidays", { type: Boolean, required: true });
defineProps({ options: { type: Array, required: true } }); // [{ value, label, dot }]
const emit = defineEmits(["today"]);
function toggle(v) {
  departments.value = departments.value.includes(v) ? departments.value.filter((x) => x !== v) : [...departments.value, v];
}
const ITEM = "flex items-center gap-2.5 px-2.5 min-h-[2.75rem] rounded-lg text-sm text-gray-800 outline-none cursor-pointer select-none data-[highlighted]:bg-gray-100";
const BOX = "flex h-4 w-4 shrink-0 items-center justify-center rounded border text-[10px] font-bold text-white";
const box = (on) => [BOX, on ? "bg-brand-600 border-brand-600" : "border-gray-300 bg-white"];
</script>

<template>
  <DropdownMenuRoot :modal="false">
    <DropdownMenuTrigger class="relative shrink-0 w-9 h-9 inline-flex items-center justify-center rounded-xl bg-white border border-gray-200 text-gray-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                         :aria-label="departments.length ? `Today, holidays and departments (${departments.length} chosen)` : 'Today, holidays and departments'">
      <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" d="M4 7h9m5 0h2M4 17h2m5 0h9" /><circle cx="15.5" cy="7" r="2.5" /><circle cx="8.5" cy="17" r="2.5" /></svg>
      <span v-if="departments.length" class="absolute -top-1 -right-1 min-w-[1.1rem] h-[1.1rem] px-1 rounded-full bg-brand-600 text-white text-[10px] font-bold leading-[1.1rem] text-center" aria-hidden="true">{{ departments.length }}</span>
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <!-- No focus back to the button: "Today" has just moved the page. -->
      <DropdownMenuContent align="end" :side-offset="6" :collision-padding="12" class="z-[55] w-60 max-h-[70dvh] overflow-y-auto rounded-xl bg-white p-1 shadow-xl ring-1 ring-gray-200" @close-auto-focus.prevent>
        <DropdownMenuItem :class="ITEM" class="font-semibold" @select="emit('today')">Go to today</DropdownMenuItem>
        <DropdownMenuCheckboxItem v-model="holidays" :class="ITEM" @select.prevent>
          <span :class="box(holidays)">{{ holidays ? "✓" : "" }}</span>Show holidays
        </DropdownMenuCheckboxItem>
        <DropdownMenuSeparator class="my-1 h-px bg-gray-100" />
        <DropdownMenuLabel class="px-2.5 pt-1.5 text-xs font-semibold text-gray-500">Departments</DropdownMenuLabel>
        <DropdownMenuItem :class="ITEM" @select.prevent="departments = []">
          <span :class="box(!departments.length)">{{ departments.length ? "" : "✓" }}</span>All departments
        </DropdownMenuItem>
        <DropdownMenuCheckboxItem v-for="o in options" :key="o.value" :model-value="departments.includes(o.value)" :class="ITEM" @update:model-value="toggle(o.value)" @select.prevent>
          <span :class="box(departments.includes(o.value))">{{ departments.includes(o.value) ? "✓" : "" }}</span>
          <span class="w-2 h-2 shrink-0 rounded-full" :class="o.dot" />{{ o.label }}
        </DropdownMenuCheckboxItem>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>
