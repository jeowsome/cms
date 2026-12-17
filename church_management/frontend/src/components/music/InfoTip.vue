<script setup>
/** Small "i" button that opens an explanation popover (click, Escape or outside click closes). */
import { onBeforeUnmount, onMounted, ref } from "vue";

defineProps({
  title: { type: String, required: true },
  align: { type: String, default: "left" }, // left | right
  dark: { type: Boolean, default: false },
});
const open = ref(false);
const root = ref(null);

function onDoc(e) {
  if (open.value && root.value && !root.value.contains(e.target)) open.value = false;
}
function onKey(e) {
  if (e.key === "Escape") open.value = false;
}
onMounted(() => {
  document.addEventListener("click", onDoc);
  document.addEventListener("keydown", onKey);
});
onBeforeUnmount(() => {
  document.removeEventListener("click", onDoc);
  document.removeEventListener("keydown", onKey);
});
</script>

<template>
  <span ref="root" class="relative inline-flex">
    <button
      type="button"
      class="flex h-5 w-5 items-center justify-center rounded-full text-[11px] font-bold transition"
      :class="dark ? 'bg-white/15 text-white hover:bg-white/25' : 'bg-stone-100 text-stone-500 hover:bg-stone-200 hover:text-stone-700'"
      :aria-expanded="open"
      :aria-label="`About ${title}`"
      @click.stop="open = !open"
    >i</button>
    <div
      v-if="open"
      class="absolute top-7 z-40 w-72 max-w-[80vw] rounded-2xl bg-stone-900 p-4 text-left text-white shadow-2xl"
      :class="align === 'right' ? 'right-0' : 'left-0'"
    >
      <p class="text-sm font-bold">{{ title }}</p>
      <div class="mt-1.5 space-y-1.5 text-[13px] leading-relaxed text-stone-300"><slot /></div>
    </div>
  </span>
</template>
