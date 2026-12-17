<script setup>
/**
 * Pick Song Tags: toggle existing ones, or type a new name to add it (the
 * server creates missing tags on save). v-model is a list of tag names.
 */
import { computed, ref } from "vue";
import { useSongsStore } from "@/stores/songs";
import { tagClass } from "@/utils/songTags";

const model = defineModel({ type: Array, default: () => [] });
const store = useSongsStore();
const typed = ref("");

const known = computed(() => {
  const names = new Set(store.tags.map((t) => t.name));
  // Tags typed in this session but not saved yet still show as chips.
  return [...store.tags, ...model.value.filter((n) => !names.has(n)).map((n) => ({ name: n, color: "slate" }))];
});

function toggle(name) {
  model.value = model.value.includes(name) ? model.value.filter((t) => t !== name) : [...model.value, name];
}

function addTyped() {
  const name = typed.value.trim();
  if (!name) return;
  const existing = store.tags.find((t) => t.name.toLowerCase() === name.toLowerCase());
  const finalName = existing ? existing.name : name;
  if (!model.value.includes(finalName)) model.value = [...model.value, finalName];
  typed.value = "";
}
</script>

<template>
  <div>
    <div class="flex flex-wrap gap-1.5">
      <button
        v-for="t in known" :key="t.name"
        type="button"
        class="px-2.5 py-1 rounded-full text-[11px] font-bold transition"
        :class="model.includes(t.name) ? 'bg-ink-900 text-white' : tagClass(t.color) + ' opacity-70 hover:opacity-100'"
        :aria-pressed="model.includes(t.name)"
        @click="toggle(t.name)"
      >{{ model.includes(t.name) ? "✓ " : "" }}{{ t.name }}</button>
    </div>
    <div class="mt-2 flex gap-2">
      <input
        v-model="typed"
        placeholder="New tag…"
        class="flex-1 min-w-0 px-3 py-1.5 bg-ink-50 border border-ink-200 rounded-lg text-xs focus:bg-white focus:border-rose-500 outline-none"
        @keydown.enter.prevent="addTyped"
      />
      <button type="button" class="px-3 py-1.5 text-xs font-bold text-rose-700 rounded-lg ring-1 ring-rose-200 hover:bg-rose-50 disabled:opacity-40" :disabled="!typed.trim()" @click="addTyped">Add</button>
    </div>
  </div>
</template>
