<script setup>
/**
 * Disbursement Purpose picker: type to filter, arrow keys + Enter to pick,
 * and "Create “…”" when nothing matches. New names go through
 * disbursement.create_purpose, which reuses an existing name (any case) and
 * flags near-matches (plurals, misspellings) before creating.
 */
import { computed, ref } from "vue";
import { useQueryCache } from "@pinia/colada";
import {
  ComboboxAnchor, ComboboxContent, ComboboxEmpty, ComboboxInput, ComboboxItem,
  ComboboxPortal, ComboboxRoot, ComboboxTrigger, ComboboxViewport,
} from "reka-ui";
import { call } from "@/composables/useFrappeApi";

const props = defineProps({
  modelValue: { type: String, default: "" },
  options: { type: Array, default: () => [] }, // [{ name }]
  placeholder: { type: String, default: "Search or create a purpose" },
});
const emit = defineEmits(["update:modelValue"]);

const queryCache = useQueryCache();
const search = ref("");
const creating = ref(false);
const similar = ref([]); // near-matches for `pending`
const pending = ref("");
const error = ref("");
// Choosing "Create" isn't a real value: redraw the box so it shows the current one.
const rootKey = ref(0);

const CREATE = "\u0000create";
const names = computed(() => (props.options || []).map((o) => o.name || o).filter(Boolean));
const term = computed(() => search.value.trim());
const filtered = computed(() => {
  const t = term.value.toLowerCase();
  return t ? names.value.filter((n) => n.toLowerCase().includes(t)) : names.value;
});
const canCreate = computed(() => term.value && !names.value.some((n) => n.toLowerCase() === term.value.toLowerCase()));

function pick(v) {
  if (v === CREATE) return create(term.value);
  similar.value = [];
  error.value = "";
  emit("update:modelValue", v || "");
}

async function create(name, force = false) {
  if (!name) return;
  creating.value = true;
  error.value = "";
  try {
    const r = await call("church_management.api.disbursement.create_purpose", { purpose: name, force: force ? 1 : 0 });
    if (r.similar) {
      similar.value = r.similar;
      pending.value = name;
      return;
    }
    similar.value = [];
    queryCache.invalidateQueries({ key: ["purposes"] });
    emit("update:modelValue", r.name);
    search.value = "";
  } catch (e) {
    error.value = e.message || "Could not create the purpose.";
  } finally {
    creating.value = false;
    rootKey.value++;
  }
}
</script>

<template>
  <div>
    <ComboboxRoot
      :key="rootKey"
      :model-value="modelValue || undefined"
      ignore-filter
      open-on-click
      reset-search-term-on-blur
      @update:model-value="pick"
    >
      <ComboboxAnchor class="cm-field flex items-center gap-1 !pr-1">
        <ComboboxInput
          class="min-w-0 flex-1 bg-transparent outline-none placeholder:text-gray-400"
          :placeholder="placeholder"
          :display-value="(v) => (v === CREATE ? '' : v || '')"
          @input="search = $event.target.value"
          @focus="search = ''"
        />
        <button
          v-if="modelValue"
          type="button"
          class="rounded-md p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
          aria-label="Clear purpose"
          @click="emit('update:modelValue', '')"
        >
          <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" /></svg>
        </button>
        <ComboboxTrigger class="rounded-md p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600" aria-label="Show purposes">
          <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
        </ComboboxTrigger>
      </ComboboxAnchor>

      <ComboboxPortal>
        <ComboboxContent
          position="popper"
          :side-offset="4"
          class="z-[80] w-[var(--reka-combobox-trigger-width)] overflow-hidden rounded-xl border border-gray-200 bg-white shadow-lg"
        >
          <ComboboxViewport class="max-h-60 overflow-y-auto p-1">
            <ComboboxItem
              v-for="n in filtered" :key="n" :value="n"
              class="flex cursor-pointer items-center justify-between rounded-lg px-3 py-2 text-sm text-gray-800 outline-none data-[highlighted]:bg-blue-50 data-[highlighted]:text-blue-900"
            >
              {{ n }}
              <svg v-if="n === modelValue" class="h-4 w-4 text-blue-600" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
            </ComboboxItem>
            <ComboboxItem
              v-if="canCreate"
              :value="CREATE"
              class="flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-blue-700 outline-none data-[highlighted]:bg-blue-50"
            >
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" /></svg>
              Create “{{ term }}”
            </ComboboxItem>
            <ComboboxEmpty v-if="!canCreate" class="px-3 py-2 text-sm text-gray-500">Type to add a new purpose.</ComboboxEmpty>
          </ComboboxViewport>
        </ComboboxContent>
      </ComboboxPortal>
    </ComboboxRoot>

    <p v-if="creating" class="mt-1.5 text-xs text-gray-500">Creating…</p>
    <div v-if="similar.length" class="mt-2 rounded-xl bg-amber-50 p-3 text-xs text-amber-900 ring-1 ring-amber-200">
      <p class="font-semibold">A similar purpose already exists. Use it instead?</p>
      <div class="mt-2 flex flex-wrap gap-1.5">
        <button
          v-for="n in similar" :key="n" type="button"
          class="rounded-full bg-white px-2.5 py-1 font-semibold text-amber-900 ring-1 ring-amber-300 hover:bg-amber-100"
          @click="pick(n)"
        >{{ n }}</button>
        <button
          type="button"
          class="rounded-full px-2.5 py-1 font-semibold text-blue-700 hover:bg-blue-50"
          :disabled="creating"
          @click="create(pending, true)"
        >Create “{{ pending }}” anyway</button>
      </div>
    </div>
    <p v-if="error" class="mt-1.5 text-xs text-red-600">{{ error }}</p>
  </div>
</template>
