<script setup>
/** Bottom sheet on phones, centred dialog on larger screens. */
defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, required: true },
  subtitle: { type: String, default: "" },
});
const emit = defineEmits(["close"]);
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="fixed inset-0 z-[60] flex items-end sm:items-center justify-center p-4" @keydown.esc="emit('close')">
      <div class="absolute inset-0 bg-black/40" @click="emit('close')" />
      <div class="relative w-full max-w-md bg-white rounded-2xl shadow-xl flex flex-col anim-pop" role="dialog" aria-modal="true" :aria-label="title">
        <div class="flex items-start justify-between px-5 pt-5 pb-3 border-b border-gray-100">
          <div class="min-w-0">
            <h3 class="text-lg font-bold text-gray-900">{{ title }}</h3>
            <p v-if="subtitle" class="text-xs text-gray-500 mt-0.5">{{ subtitle }}</p>
          </div>
          <button
            type="button"
            class="p-1.5 -mr-1 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100"
            aria-label="Close"
            @click="emit('close')"
          >
            <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        </div>
        <div class="p-5 space-y-4 overflow-y-auto max-h-[70vh]">
          <slot />
        </div>
        <div class="px-5 py-4 border-t border-gray-100 flex gap-3">
          <slot name="footer" />
        </div>
      </div>
    </div>
  </Teleport>
</template>
