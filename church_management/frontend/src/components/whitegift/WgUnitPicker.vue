<script setup>
import { computed, nextTick, ref } from "vue";

/**
 * Searchable unit picker: common units for gifts in kind, filtered as you
 * type. A unit that isn't listed can still be used ("Use “…”").
 */
const DEFAULT_UNITS = [
  "Piece", "Pack", "Box", "Sack", "Bag", "Kilo", "Gram", "Liter", "Milliliter", "Gallon",
  "Bottle", "Can", "Jar", "Sachet", "Pouch", "Tray", "Dozen", "Set", "Pair", "Bundle",
  "Roll", "Ream", "Carton", "Loaf", "Unit",
];

const model = defineModel({ type: String, default: "" });
const props = defineProps({
  disabled: { type: Boolean, default: false },
  extra: { type: Array, default: () => [] }, // units already used on this count
});

const open = ref(false);
const query = ref("");
const active = ref(0);
const inputEl = ref(null);
const listEl = ref(null);
const uid = `wg-unit-${Math.random().toString(36).slice(2, 8)}`;

const all = computed(() => {
  const seen = new Set();
  return [...DEFAULT_UNITS, ...props.extra].filter((u) => {
    const k = String(u || "").trim().toLowerCase();
    if (!k || seen.has(k)) return false;
    seen.add(k);
    return true;
  });
});
const options = computed(() => {
  const q = query.value.trim().toLowerCase();
  const list = q ? all.value.filter((u) => u.toLowerCase().includes(q)) : all.value;
  // Starts-with matches first
  const sorted = q ? [...list].sort((a, b) => a.toLowerCase().startsWith(q) === b.toLowerCase().startsWith(q) ? 0 : a.toLowerCase().startsWith(q) ? -1 : 1) : list;
  const custom = q && !all.value.some((u) => u.toLowerCase() === q) ? [{ custom: true, value: query.value.trim() }] : [];
  return [...sorted.map((u) => ({ value: u })), ...custom];
});

function show() {
  if (props.disabled) return;
  query.value = "";
  active.value = Math.max(0, options.value.findIndex((o) => o.value === model.value));
  open.value = true;
  nextTick(scrollActive);
}
function choose(o) {
  model.value = o.value;
  open.value = false;
  query.value = "";
}
function close() {
  // Typed text that wasn't picked is kept as the unit
  if (open.value && query.value.trim()) model.value = query.value.trim();
  open.value = false;
  query.value = "";
}
function onInput(e) {
  query.value = e.target.value;
  open.value = true;
  active.value = 0;
}
function move(step) {
  if (!open.value) return show();
  const n = options.value.length;
  if (!n) return;
  active.value = (active.value + step + n) % n;
  nextTick(scrollActive);
}
function scrollActive() {
  listEl.value?.children[active.value]?.scrollIntoView({ block: "nearest" });
}
function onEnter(e) {
  if (!open.value) return;
  e.preventDefault();
  const o = options.value[active.value];
  if (o) choose(o);
  else close();
}
</script>

<template>
  <div class="relative">
    <input
      ref="inputEl"
      type="text"
      role="combobox"
      autocomplete="off"
      :aria-expanded="open"
      :aria-controls="uid"
      :aria-activedescendant="open && options[active] ? `${uid}-${active}` : undefined"
      :value="open ? query : model"
      :placeholder="open ? model || 'Search units…' : 'Choose unit…'"
      :disabled="disabled"
      class="cm-field cm-select"
      @focus="show"
      @click="!open && show()"
      @input="onInput"
      @keydown.down.prevent="move(1)"
      @keydown.up.prevent="move(-1)"
      @keydown.enter="onEnter"
      @keydown.esc.prevent="open = false; query = ''"
      @keydown.tab="close"
      @blur="close"
    />
    <ul
      v-if="open"
      :id="uid"
      ref="listEl"
      role="listbox"
      class="absolute z-40 mt-1 w-full min-w-[10rem] max-h-56 overflow-y-auto rounded-xl border border-gray-200 bg-white py-1 shadow-lg"
    >
      <li
        v-for="(o, i) in options" :id="`${uid}-${i}`" :key="(o.custom ? '+' : '') + o.value"
        role="option"
        :aria-selected="o.value === model"
        class="px-3 py-2 text-sm cursor-pointer flex items-center justify-between gap-2"
        :class="i === active ? 'bg-brand-50 text-brand-700' : 'text-gray-700'"
        @mousedown.prevent="choose(o)"
        @mousemove="active = i"
      >
        <span v-if="o.custom">Use “<b>{{ o.value }}</b>”</span>
        <span v-else>{{ o.value }}</span>
        <svg v-if="o.value === model && !o.custom" class="w-4 h-4 text-brand-600 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4.5 12.75l6 6 9-13.5" /></svg>
      </li>
      <li v-if="!options.length" class="px-3 py-2 text-sm text-gray-400">No units</li>
    </ul>
  </div>
</template>
