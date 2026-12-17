<script setup>
/**
 * Arrangement notes as pills, e.g. "Intro", "Stanza 1 (less beat)", "Chorus x2".
 * Typing suggests the song's own section labels:
 *   Enter / click  → add the highlighted suggestion (or the typed text) now
 *   Tab / ✎        → put the suggestion in the box to add details first
 *   Backspace ×2   → in an empty box, highlights then removes the last pill
 * Pills can be clicked to edit in place and dragged to reorder.
 * v-model is the notes text, one pill per line.
 */
import { computed, nextTick, ref } from "vue";

const props = defineProps({
  modelValue: { type: String, default: "" },
  // Section labels of the song, in order (from its chart).
  sections: { type: Array, default: () => [] },
  placeholder: { type: String, default: "Type a section, e.g. Sta… for Stanza 1" },
});
const emit = defineEmits(["update:modelValue"]);

const GENERIC = ["Intro", "Instrumental", "Interlude", "Ending", "Outro", "Repeat"];

const pills = computed(() => props.modelValue.split("\n").map((l) => l.trim()).filter(Boolean));
const text = ref("");
const editing = ref(-1); // index of the pill being edited in place, or -1
const focused = ref(false);
const active = ref(-1); // suggestion picked with the arrow keys
const input = ref(null);
const editInput = ref(null); // set through a function ref (the input lives in a v-for)
const editText = ref("");
const dragFrom = ref(-1);
const deleteArmed = ref(false); // first Backspace in an empty box highlights the last pill

function save(list) {
  emit("update:modelValue", list.join("\n"));
}

const options = computed(() => {
  const seen = new Set();
  return [...props.sections, ...GENERIC].filter((s) => {
    const k = s.toLowerCase();
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
});

const query = computed(() => (editing.value >= 0 ? editText.value : text.value).trim());

const suggestions = computed(() => {
  const q = query.value.toLowerCase();
  if (!q) return options.value.slice(0, 12);
  return options.value
    .filter((o) => {
      const l = o.toLowerCase();
      return l !== q && (l.startsWith(q) || l.split(/[\s/-]+/).some((w) => w.startsWith(q)));
    })
    .slice(0, 8);
});

// Which row Enter will take: the arrow-key choice; else, for a partial word
// ("Sta"), the first suggestion; else (-1) the typed text itself.
const current = computed(() => {
  if (active.value >= 0) return active.value;
  const q = query.value.toLowerCase();
  if (!q || !suggestions.value.length) return -1;
  return options.value.some((o) => o.toLowerCase() === q) ? -1 : 0;
});

function commit(value) {
  const v = (value || "").trim();
  if (editing.value >= 0) {
    const list = [...pills.value];
    if (v) list[editing.value] = v;
    else list.splice(editing.value, 1);
    editing.value = -1;
    save(list);
    nextTick(() => input.value?.focus());
  } else if (v) {
    save([...pills.value, v]);
  }
  text.value = "";
  active.value = -1;
}

// Put a suggestion in the box so details like "(less beat)" can follow.
function fill(s) {
  if (editing.value >= 0) {
    editText.value = s + " ";
    nextTick(() => editInput.value?.focus());
  } else {
    text.value = s + " ";
    nextTick(() => input.value?.focus());
  }
  active.value = -1;
}

function onKey(e) {
  const list = suggestions.value;
  if (e.key !== "Backspace") deleteArmed.value = false;
  // Arrows move from the row that is highlighted now (Stanza 1 after "sta").
  if (e.key === "ArrowDown" && list.length) {
    e.preventDefault();
    active.value = (current.value + 1) % list.length;
  } else if (e.key === "ArrowUp" && list.length) {
    e.preventDefault();
    active.value = current.value <= 0 ? list.length - 1 : current.value - 1;
  } else if (e.key === "Enter") {
    e.preventDefault();
    commit(current.value >= 0 ? list[current.value] : query.value);
  } else if (e.key === "Tab" && current.value >= 0 && list[current.value] && query.value) {
    e.preventDefault();
    fill(list[current.value]);
  } else if (e.key === "Backspace" && !text.value && editing.value < 0 && pills.value.length) {
    e.preventDefault();
    if (deleteArmed.value) {
      save(pills.value.slice(0, -1));
      deleteArmed.value = false;
    } else {
      deleteArmed.value = true;
    }
  } else if (e.key === "Escape") {
    active.value = -1;
    if (editing.value >= 0) editing.value = -1;
  }
}

function remove(i) {
  save(pills.value.filter((_, j) => j !== i));
}

function startEdit(i) {
  editing.value = i;
  editText.value = pills.value[i];
  active.value = -1;
  nextTick(() => editInput.value?.focus());
}
function finishEdit() {
  if (editing.value >= 0) commit(editText.value);
}

function onDrop(i) {
  const from = dragFrom.value;
  dragFrom.value = -1;
  if (from < 0 || from === i) return;
  const list = [...pills.value];
  const [moved] = list.splice(from, 1);
  list.splice(i, 0, moved);
  save(list);
}

const rootEl = ref(null);
function blur(e) {
  // Focus moving between this box's own inputs (e.g. after editing a pill)
  // must not close the suggestions.
  if (rootEl.value?.contains(e?.relatedTarget)) return;
  setTimeout(() => {
    if (rootEl.value?.contains(document.activeElement)) return;
    focused.value = false;
    active.value = -1;
    deleteArmed.value = false;
    if (editing.value >= 0) finishEdit();
  }, 150);
}
</script>

<template>
  <div ref="rootEl" class="relative">
    <div
      class="flex flex-wrap items-center gap-1.5 px-2 py-2 bg-ink-50 border border-ink-200 rounded-lg focus-within:bg-white focus-within:border-rose-500 min-h-[2.75rem] cursor-text"
      @click.self="input?.focus()"
    >
      <template v-for="(p, i) in pills" :key="i + p">
        <input
          v-if="editing === i"
          :ref="(el) => { if (el) editInput = el; }"
          v-model="editText"
          class="px-2 py-1 text-xs rounded-full bg-white ring-2 ring-rose-400 outline-none"
          :style="{ width: Math.max(8, editText.length + 2) + 'ch' }"
          :aria-label="`Edit note ${p}`"
          @keydown="onKey"
          @focus="focused = true"
          @blur="blur"
        />
        <span
          v-else
          draggable="true"
          class="group inline-flex items-center gap-1 pl-2.5 pr-1 py-1 rounded-full text-xs font-semibold bg-white text-ink-800 ring-1 ring-ink-200 hover:ring-rose-300 cursor-grab"
          :class="[dragFrom === i ? 'opacity-40' : '', deleteArmed && i === pills.length - 1 ? '!ring-2 !ring-rose-500 !bg-rose-50' : '']"
          @dragstart="dragFrom = i"
          @dragend="dragFrom = -1"
          @dragover.prevent
          @drop.prevent="onDrop(i)"
        >
          <button type="button" class="text-left" title="Click to edit, drag to reorder" @click="startEdit(i)">{{ p }}</button>
          <button
            type="button"
            class="w-4 h-4 rounded-full text-[10px] leading-none text-ink-400 hover:bg-rose-600 hover:text-white flex items-center justify-center"
            :aria-label="`Remove ${p}`"
            @click="remove(i)"
          >✕</button>
        </span>
      </template>
      <input
        ref="input"
        v-model="text"
        class="flex-1 min-w-[10rem] bg-transparent text-sm outline-none px-1 py-0.5"
        :placeholder="pills.length ? 'Add another…' : placeholder"
        aria-label="Add arrangement note"
        role="combobox"
        :aria-expanded="focused && suggestions.length > 0"
        @keydown="onKey"
        @focus="focused = true"
        @blur="blur"
        @input="active = -1; deleteArmed = false"
      />
    </div>

    <div
      v-if="focused && (query || suggestions.length)"
      class="absolute z-20 left-0 mt-1 w-72 max-w-full bg-white rounded-xl shadow-xl ring-1 ring-ink-200 py-1"
      role="listbox"
    >
      <!-- What Enter does with the typed text -->
      <button
        v-if="query"
        type="button"
        role="option"
        :aria-selected="current === -1"
        class="w-full text-left px-3 py-1.5 text-sm flex items-center gap-2"
        :class="current === -1 ? 'bg-rose-50 text-rose-800' : 'text-ink-700 hover:bg-ink-50'"
        @mousedown.prevent="commit(query)"
      >
        <kbd class="text-[10px] font-sans font-bold px-1.5 py-0.5 rounded bg-white ring-1 ring-ink-200 text-ink-500">↵</kbd>
        <span class="truncate">{{ editing >= 0 ? "Save" : "Add" }} “{{ query }}”</span>
      </button>

      <div v-if="suggestions.length" class="px-3 pt-1.5 pb-1 text-[10px] font-black uppercase tracking-widest text-ink-400">
        {{ sections.length ? "Sections in this song" : "Suggestions" }}
      </div>
      <div
        v-for="(s, i) in suggestions" :key="s"
        role="option"
        :aria-selected="i === current"
        class="flex items-center"
        :class="i === current ? 'bg-rose-50' : 'hover:bg-ink-50'"
      >
        <button
          type="button"
          class="flex-1 text-left px-3 py-1.5 text-sm flex items-center gap-2"
          :class="i === current ? 'text-rose-800 font-semibold' : 'text-ink-800'"
          @mousedown.prevent="commit(s)"
        >
          <kbd v-if="i === current" class="text-[10px] font-sans font-bold px-1.5 py-0.5 rounded bg-white ring-1 ring-rose-200 text-rose-600">↵</kbd>
          {{ s }}
        </button>
        <button
          type="button"
          class="px-2.5 py-1.5 text-[11px] text-ink-400 hover:text-rose-700"
          :title="`Add details to ${s} first (Tab)`"
          :aria-label="`Add ${s} with details`"
          @mousedown.prevent="fill(s)"
        >✎ details</button>
      </div>

      <div class="px-3 pt-1.5 pb-1 mt-1 border-t border-ink-100 text-[10px] text-ink-500 flex flex-wrap gap-x-3 gap-y-0.5">
        <span><kbd class="font-sans font-bold">↵ Enter</kbd> add</span>
        <span><kbd class="font-sans font-bold">Tab</kbd> add with details</span>
        <span><kbd class="font-sans font-bold">↑↓</kbd> choose</span>
        <span v-if="pills.length"><kbd class="font-sans font-bold">⌫</kbd> twice removes last</span>
      </div>
    </div>
  </div>
</template>
