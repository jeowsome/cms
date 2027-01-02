<script setup>
import { ref } from "vue";
import {
  DropdownMenuCheckboxItem, DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRadioGroup,
  DropdownMenuRadioItem, DropdownMenuRoot, DropdownMenuTrigger,
} from "reka-ui";

/**
 * A dropdown of choices. With `multiple` it stays open while ticking and an
 * empty list means "all" (`allLabel`); otherwise it picks one and closes.
 * options: [{ value, label, dot? }] where `dot` is a colour class.
 */
const props = defineProps({
  modelValue: { type: [Array, String], required: true },
  options: { type: Array, required: true },
  label: { type: String, required: true }, // what is chosen, for screen readers
  text: { type: String, required: true }, // what the button shows
  suffix: { type: String, default: "" }, // extra word, where there is room for it
  multiple: { type: Boolean, default: false },
  allLabel: { type: String, default: "All" },
});
const emit = defineEmits(["update:modelValue"]);
function toggle(v) {
  emit("update:modelValue", props.modelValue.includes(v) ? props.modelValue.filter((x) => x !== v) : [...props.modelValue, v]);
}
const trigger = ref(null);
/** Back to the button without scrolling to it: the list may just have moved to a month. */
function refocus(e) {
  e.preventDefault();
  trigger.value?.$el?.focus({ preventScroll: true });
}
const ITEM = "flex items-center gap-2 px-2.5 py-2 rounded-lg text-sm text-gray-800 outline-none cursor-pointer select-none data-[highlighted]:bg-gray-100";
</script>

<template>
  <DropdownMenuRoot :modal="false">
    <DropdownMenuTrigger ref="trigger" class="inline-flex items-center gap-1.5 h-9 min-w-0 max-w-[14rem] px-3 rounded-xl bg-white border border-gray-200 text-xs font-semibold text-gray-700 hover:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500" :aria-label="`${label}: ${text}`">
      <span class="truncate">{{ text }}<span v-if="suffix" class="hidden lg:inline">&nbsp;{{ suffix }}</span></span>
      <svg class="w-3.5 h-3.5 shrink-0 text-gray-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
    </DropdownMenuTrigger>
    <DropdownMenuPortal>
      <DropdownMenuContent @close-auto-focus="refocus" align="start" :side-offset="4" class="z-[55] min-w-[11rem] max-h-[60vh] overflow-y-auto rounded-xl bg-white p-1 shadow-xl ring-1 ring-gray-200">
        <template v-if="multiple">
          <DropdownMenuItem :class="ITEM" class="font-semibold" @select.prevent="emit('update:modelValue', [])">
            <span class="w-4 text-brand-600">{{ modelValue.length ? "" : "✓" }}</span>{{ allLabel }}
          </DropdownMenuItem>
          <DropdownMenuCheckboxItem v-for="o in options" :key="o.value" :model-value="modelValue.includes(o.value)" :class="ITEM"
                                    @update:model-value="toggle(o.value)" @select.prevent>
            <span class="flex h-4 w-4 items-center justify-center rounded border text-[10px] font-bold text-white" :class="modelValue.includes(o.value) ? 'bg-brand-600 border-brand-600' : 'border-gray-300 bg-white'">{{ modelValue.includes(o.value) ? "✓" : "" }}</span>
            <span v-if="o.dot" class="w-2 h-2 rounded-full" :class="o.dot" />{{ o.label }}
          </DropdownMenuCheckboxItem>
        </template>
        <DropdownMenuRadioGroup v-else :model-value="modelValue" @update:model-value="(v) => emit('update:modelValue', v)">
          <DropdownMenuRadioItem v-for="o in options" :key="o.value" :value="o.value" :class="ITEM">
            <span class="w-4 text-brand-600">{{ o.value === modelValue ? "✓" : "" }}</span>{{ o.label }}
          </DropdownMenuRadioItem>
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenuPortal>
  </DropdownMenuRoot>
</template>
