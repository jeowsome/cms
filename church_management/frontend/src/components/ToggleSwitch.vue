<script setup>
/** A labelled on/off switch. */
defineProps({ modelValue: { type: Boolean, default: false }, label: { type: String, required: true } });
const emit = defineEmits(["update:modelValue"]);
</script>

<template>
  <button type="button" role="switch" :aria-checked="modelValue" class="inline-flex items-center gap-2 h-9 sm:px-1 text-xs font-semibold text-gray-700 rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
          @click="emit('update:modelValue', !modelValue)">
    <span class="relative inline-flex h-5 w-9 shrink-0 rounded-full transition-colors" :class="modelValue ? 'bg-brand-600' : 'bg-gray-300'">
      <span class="absolute top-0.5 left-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform" :class="modelValue ? 'translate-x-4' : ''" />
    </span>
    {{ label }}
  </button>
</template>
