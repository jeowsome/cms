<script setup>
/**
 * Searchable dropdown: type to filter, arrow keys + Enter (or click) to pick.
 * options: [{ value, label, hint? }]. Matches the label, value and hint, so
 * "general" finds "General Cash - JBC" and a worker by any part of the name.
 */
import { computed, ref } from "vue";
import {
  ComboboxAnchor, ComboboxContent, ComboboxEmpty, ComboboxInput, ComboboxItem,
  ComboboxPortal, ComboboxRoot, ComboboxTrigger, ComboboxViewport,
} from "reka-ui";

const props = defineProps({
  modelValue: { type: [String, Number], default: "" },
  options: { type: Array, default: () => [] },
  placeholder: { type: String, default: "Search…" },
  clearable: { type: Boolean, default: true },
  emptyText: { type: String, default: "No matches." },
});
const emit = defineEmits(["update:modelValue"]);

const search = ref("");
const labelOf = computed(() => Object.fromEntries(props.options.map((o) => [o.value, o.label])));
const filtered = computed(() => {
  const words = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return props.options;
  return props.options.filter((o) => {
    const hay = `${o.label} ${o.value} ${o.hint || ""}`.toLowerCase();
    return words.every((w) => hay.includes(w));
  });
});
</script>

<template>
  <div class="min-w-0">
  <ComboboxRoot
    :model-value="modelValue || undefined"
    ignore-filter
    open-on-click
    reset-search-term-on-blur
    @update:model-value="(v) => emit('update:modelValue', v ?? '')"
  >
    <ComboboxAnchor class="cm-field flex items-center gap-1 !pr-1">
      <ComboboxInput
        class="min-w-0 flex-1 truncate bg-transparent outline-none placeholder:text-gray-400"
        :placeholder="placeholder"
        :display-value="(v) => labelOf[v] ?? v ?? ''"
        @input="search = $event.target.value"
        @focus="search = ''"
      />
      <button
        v-if="clearable && modelValue"
        type="button"
        class="rounded-md p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
        aria-label="Clear"
        @click="emit('update:modelValue', '')"
      >
        <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" /></svg>
      </button>
      <ComboboxTrigger class="rounded-md p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600" aria-label="Show options">
        <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
      </ComboboxTrigger>
    </ComboboxAnchor>

    <ComboboxPortal>
      <ComboboxContent
        position="popper"
        :side-offset="4"
        class="z-[80] w-[var(--reka-combobox-trigger-width)] min-w-48 overflow-hidden rounded-xl border border-gray-200 bg-white shadow-lg"
      >
        <ComboboxViewport class="max-h-60 overflow-y-auto p-1">
          <ComboboxItem
            v-for="o in filtered" :key="o.value" :value="o.value"
            class="flex cursor-pointer items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm text-gray-800 outline-none data-[highlighted]:bg-blue-50 data-[highlighted]:text-blue-900"
          >
            <span class="min-w-0">
              <span class="block truncate">{{ o.label }}</span>
              <span v-if="o.hint" class="block truncate text-xs text-gray-500">{{ o.hint }}</span>
            </span>
            <svg v-if="o.value === modelValue" class="h-4 w-4 shrink-0 text-blue-600" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
          </ComboboxItem>
          <ComboboxEmpty class="px-3 py-2 text-sm text-gray-500">{{ emptyText }}</ComboboxEmpty>
        </ComboboxViewport>
      </ComboboxContent>
    </ComboboxPortal>
  </ComboboxRoot>
  </div>
</template>
