<script setup>
/** Create, rename, recolour and delete Song Tags (Worship Leader). */
import { onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useSongsStore } from "@/stores/songs";
import { SWATCH, TAG_COLORS, tagClass } from "@/utils/songTags";

const emit = defineEmits(["close", "changed"]);
const store = useSongsStore();

const editing = ref(null); // { name|null, tag_name, color, description }
const busy = ref(false);
const error = ref("");
const confirmDelete = ref(null);

onMounted(() => store.loadTags());

function startNew() {
  editing.value = { name: null, tag_name: "", color: "rose", description: "" };
  error.value = "";
}
function startEdit(t) {
  editing.value = { name: t.name, tag_name: t.name, color: t.color || "rose", description: t.description || "" };
  error.value = "";
}

async function save() {
  if (!editing.value.tag_name.trim()) return;
  busy.value = true;
  error.value = "";
  try {
    await call(store.API + "save_tag", editing.value);
    editing.value = null;
    await store.loadTags();
    emit("changed");
  } catch (e) {
    error.value = e.message || "Could not save tag.";
  } finally {
    busy.value = false;
  }
}

async function remove(t) {
  busy.value = true;
  error.value = "";
  try {
    await call(store.API + "delete_tag", { name: t.name });
    confirmDelete.value = null;
    await store.loadTags();
    emit("changed");
  } catch (e) {
    error.value = e.message || "Could not delete tag.";
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-end md:items-center justify-center md:p-4">
    <div class="absolute inset-0 bg-black/40" @click="emit('close')" />
    <div class="relative bg-white w-full md:max-w-md rounded-t-2xl md:rounded-2xl shadow-2xl overflow-hidden max-h-[85vh] flex flex-col">
      <div class="px-5 py-4 border-b border-ink-100 flex items-center justify-between">
        <div>
          <div class="text-[10px] font-black uppercase tracking-widest text-rose-700">Song tags</div>
          <div class="text-xs text-ink-500">Reusable labels like Christmas, Offering or Lord's Supper.</div>
        </div>
        <button class="text-ink-400 hover:text-ink-700" aria-label="Close" @click="emit('close')">✕</button>
      </div>

      <div v-if="error" class="mx-5 mt-3 px-3 py-2 rounded-lg bg-rose-50 text-rose-800 text-xs">{{ error }}</div>

      <div class="flex-1 overflow-y-auto divide-y divide-ink-100">
        <div v-for="t in store.tags" :key="t.name" class="px-5 py-2.5 flex items-center gap-3">
          <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold" :class="tagClass(t.color)">{{ t.name }}</span>
          <span class="text-[11px] text-ink-400 flex-1">{{ t.count }} {{ t.count === 1 ? "song" : "songs" }}</span>
          <template v-if="confirmDelete === t.name">
            <span class="text-[11px] text-ink-600">Remove from {{ t.count }} {{ t.count === 1 ? "song" : "songs" }}?</span>
            <button class="text-[11px] font-bold text-rose-700 hover:underline" :disabled="busy" @click="remove(t)">Delete</button>
            <button class="text-[11px] text-ink-500 hover:underline" @click="confirmDelete = null">Keep</button>
          </template>
          <template v-else>
            <button class="text-[11px] font-semibold text-ink-600 hover:text-rose-700" @click="startEdit(t)">Edit</button>
            <button class="text-[11px] font-semibold text-ink-400 hover:text-rose-700" @click="confirmDelete = t.name">Delete</button>
          </template>
        </div>
        <div v-if="!store.tags.length" class="px-5 py-6 text-center text-xs text-ink-400">No tags yet.</div>
      </div>

      <div v-if="editing" class="border-t border-ink-100 px-5 py-4 space-y-3 bg-ink-50/60">
        <div class="text-[10px] font-black uppercase tracking-widest text-ink-400">{{ editing.name ? "Edit tag" : "New tag" }}</div>
        <input
          v-model="editing.tag_name"
          placeholder="Tag name, e.g. Lord's Supper"
          class="w-full px-3 py-2 bg-white border border-ink-200 rounded-lg text-sm focus:border-rose-500 outline-none"
          @keydown.enter="save"
        />
        <div class="flex items-center gap-2">
          <button
            v-for="c in TAG_COLORS" :key="c"
            class="w-7 h-7 rounded-full ring-offset-2 transition"
            :class="[SWATCH[c], editing.color === c ? 'ring-2 ring-ink-900' : '']"
            :aria-label="c"
            :aria-pressed="editing.color === c"
            @click="editing.color = c"
          />
        </div>
        <input
          v-model="editing.description"
          placeholder="Description (optional)"
          class="w-full px-3 py-2 bg-white border border-ink-200 rounded-lg text-sm focus:border-rose-500 outline-none"
        />
        <div class="flex justify-end gap-2">
          <button class="px-3 py-1.5 text-xs text-ink-500 hover:text-ink-700" @click="editing = null">Cancel</button>
          <button class="px-3 py-1.5 text-xs font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700 disabled:bg-ink-300" :disabled="busy || !editing.tag_name.trim()" @click="save">
            {{ busy ? "Saving…" : "Save tag" }}
          </button>
        </div>
      </div>
      <div v-else class="border-t border-ink-100 px-5 py-3">
        <button class="w-full py-2 text-xs font-bold text-rose-700 rounded-lg ring-1 ring-rose-200 hover:bg-rose-50" @click="startNew">+ New tag</button>
      </div>
    </div>
  </div>
</template>
