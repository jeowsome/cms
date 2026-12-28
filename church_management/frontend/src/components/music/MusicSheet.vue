<script setup>
/**
 * Modal that is a bottom sheet on phones and a centred dialog on wider screens.
 * Escape and a backdrop click close it.
 */
import { onBeforeUnmount, onMounted, ref } from "vue";
import { sheetStack as stack } from "@/components/music/sheetStack";

const props = defineProps({
  eyebrow: { type: String, default: "" },
  title: { type: String, default: "" },
  subtitle: { type: String, default: "" },
  size: { type: String, default: "md" }, // sm | md | lg | xl
  // Keep one height whatever the content, so tabs don't move when switching.
  steady: { type: Boolean, default: false },
});
const emit = defineEmits(["close"]);
const panel = ref(null);

const id = Symbol("sheet");
function onKey(e) {
  if (e.key === "Escape" && stack[stack.length - 1] === id) emit("close");
}
onMounted(() => {
  stack.push(id);
  document.addEventListener("keydown", onKey);
  panel.value?.focus();
});
onBeforeUnmount(() => {
  stack.splice(stack.indexOf(id), 1);
  document.removeEventListener("keydown", onKey);
});

const widths = { sm: "md:max-w-sm", md: "md:max-w-lg", lg: "md:max-w-2xl", xl: "md:max-w-4xl" };
</script>

<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-[60] flex items-end justify-center md:items-center md:p-6" role="dialog" aria-modal="true" :aria-label="title">
      <div class="mt-backdrop absolute inset-0 bg-stone-950/45 backdrop-blur-[2px]" @click="emit('close')" />
      <div
        ref="panel"
        tabindex="-1"
        class="mt-panel relative flex max-h-[92dvh] w-full flex-col overflow-hidden rounded-t-3xl bg-white shadow-2xl outline-none md:rounded-3xl"
        :class="[widths[props.size], props.steady ? 'h-[88dvh] md:h-[min(44rem,88dvh)]' : '']"
      >
        <div class="mx-auto mt-2 h-1 w-10 rounded-full bg-stone-200 md:hidden" />
        <div class="flex items-start justify-between gap-3 px-5 pb-3 pt-3 md:px-6 md:pt-5">
          <div class="min-w-0">
            <p v-if="eyebrow" class="text-[11px] font-bold uppercase tracking-[0.14em] text-rose-700">{{ eyebrow }}</p>
            <h2 class="font-display text-lg font-bold leading-tight text-stone-900">{{ title }}</h2>
            <p v-if="subtitle" class="mt-0.5 text-[13px] text-stone-500">{{ subtitle }}</p>
          </div>
          <button
            class="-mr-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-stone-400 hover:bg-stone-100 hover:text-stone-700"
            aria-label="Close"
            @click="emit('close')"
          >
            <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" /></svg>
          </button>
        </div>
        <div class="min-h-0 flex-1 overflow-y-auto px-5 pb-5 md:px-6">
          <slot />
        </div>
        <div v-if="$slots.footer" class="flex flex-wrap items-center justify-end gap-2 border-t border-stone-100 bg-stone-50/70 px-5 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] md:px-6">
          <slot name="footer" />
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.mt-backdrop { animation: mt-fade 0.18s ease-out; }
.mt-panel { animation: mt-sheet 0.26s cubic-bezier(0.16, 1, 0.3, 1); }
@media (min-width: 768px) {
  .mt-panel { animation-name: mt-pop; }
}
@keyframes mt-fade { from { opacity: 0; } to { opacity: 1; } }
@keyframes mt-sheet { from { transform: translateY(24px); opacity: 0.6; } to { transform: none; opacity: 1; } }
@keyframes mt-pop { from { transform: scale(0.96) translateY(8px); opacity: 0; } to { transform: none; opacity: 1; } }
@media (prefers-reduced-motion: reduce) {
  .mt-backdrop, .mt-panel { animation: none; }
}
</style>
