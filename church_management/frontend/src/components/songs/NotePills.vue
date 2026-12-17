<script setup>
/**
 * Arrangement notes as pills, e.g. "Intro", "Stanza 1 (less beat)", "Chorus x2".
 * Typing suggests the song's own section labels; picking one fills the box so
 * details can be added before Enter. Pills can be removed, clicked to edit in
 * place, and dragged to reorder. v-model is the notes text, one pill per line.
 */
import { computed, nextTick, ref } from "vue";

const props = defineProps({
  modelValue: { type: String, default: "" },
  // Section labels of the song, in order (from its chart).
  sections: { type: Array, default: () => [] },
  placeholder: { type: String, default: "Add a note, e.g. Sta… → Stanza 1 (less beat)" },
});
const emit = defineEmits(["update:modelValue"]);

const GENERIC = ["Intro", "Instrumental", "Interlude", "Ending", "Outro", "Repeat"];

const pills = computed(() => props.modelValue.split("\n").map((l) => l.trim()).filter(Boolean));
const text = ref("");
const editing = ref(-1); // index of the pill being edited in place, or -1
const focused = ref(false);
const active = ref(-1); // highlighted suggestion
const input = ref(null);
const editInput = ref(null); // set through a function ref (the input lives in a v-for)
const editText = ref("");
const dragFrom = ref(-1);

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

const suggestions = computed(() => {
  const q = (editing.value >= 0 ? editText.value : text.value).trim().toLowerCase();
  if (!q) return focused.value ? options.value.slice(0, 12) : [];
  return options.value
    .filter((o) => {
      const l = o.toLowerCase();
      return l !== q && (l.startsWith(q) || l.split(/[\s/-]+/).some((w) => w.startsWith(q)));
    })
    .slice(0, 8);
});

// With a partial word typed ("Sta"), Enter takes the first suggestion. When the
// text is already a full option ("Chorus"), Enter adds it as typed.
const current = computed(() => {
  if (active.value >= 0) return active.value;
  const q = (editing.value >= 0 ? editText.value : text.value).trim().toLowerCase();
  if (!q || !suggestions.value.length) return -1;
  return options.value.some((o) => o.toLowerCase() === q) ? -1 : 0;
});

function add() {
  const v = text.value.trim();
  if (!v) return;
  save([...pills.value, v]);
  text.value = "";
  active.value = -1;
}

// Picking a suggestion fills the box (so "(less beat)" etc. can follow).
function choose(s) {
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
  if (e.key === "ArrowDown" && list.length) {
    e.preventDefault();
    active.value = (active.value + 1) % list.length;
  } else if (e.key === "ArrowUp" && list.length) {
    e.preventDefault();
    active.value = active.value <= 0 ? list.length - 1 : active.value - 1;
  } else if ((e.key === "Tab" || e.key === "Enter") && current.value >= 0 && list[current.value]) {
    e.preventDefault();
    choose(list[current.value]);
  } else if (e.key === "Enter") {
    e.preventDefault();
    editing.value >= 0 ? finishEdit() : add();
  } else if (e.key === "Backspace" && !text.value && editing.value < 0 && pills.value.length) {
    // Backspace in an empty box pulls the last pill back for editing (whole,
    // so stop the browser also deleting its last letter).
    e.preventDefault();
    const list = [...pills.value];
    text.value = list.pop();
    save(list);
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
  const i = editing.value;
  if (i < 0) return;
  const v = editText.value.trim();
  const list = [...pills.value];
  if (v) list[i] = v;
  else list.splice(i, 1);
  editing.value = -1;
  save(list);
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

function blur() {
  // Let a click on a suggestion land before the list closes.
  setTimeout(() => {
    focused.value = false;
    active.value = -1;
    if (editing.value >= 0) finishEdit();
  }, 150);
}
</script>

<template>
  <div class="relative">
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
          :class="dragFrom === i ? 'opacity-40' : ''"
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
        @input="active = -1"
      />
    </div>

    <div
      v-if="focused && suggestions.length"
      class="absolute z-20 left-0 mt-1 w-64 max-w-full bg-white rounded-xl shadow-xl ring-1 ring-ink-200 py-1"
      role="listbox"
    >
      <div class="px-3 pt-1 pb-1.5 text-[10px] font-black uppercase tracking-widest text-ink-400">
        {{ sections.length ? "Sections in this song" : "Suggestions" }}
      </div>
      <button
        v-for="(s, i) in suggestions" :key="s"
        type="button"
        role="option"
        :aria-selected="i === current"
        class="w-full text-left px-3 py-1.5 text-sm"
        :class="i === current ? 'bg-rose-50 text-rose-800' : 'text-ink-800 hover:bg-ink-50'"
        @mousedown.prevent="choose(s)"
      >{{ s }}</button>
      <div class="px-3 pt-1.5 pb-1 text-[10px] text-ink-400 border-t border-ink-100 mt-1">
        Pick one, add details if you like, then press Enter.
      </div>
    </div>
  </div>
</template>
