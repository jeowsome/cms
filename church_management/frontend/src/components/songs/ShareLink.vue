<script setup>
/** Turn a public share link on or off and copy it. */
import { ref } from "vue";

const props = defineProps({
  title: { type: String, default: "" },
  kind: { type: String, default: "song" }, // "song" | "setlist"
  enabled: { type: Boolean, default: false },
  url: { type: String, default: "" },
  // async (enabled) => void — turns sharing on/off on the server.
  setShared: { type: Function, required: true },
});
const emit = defineEmits(["close"]);

const busy = ref(false);
const copied = ref(false);
const error = ref("");

async function toggle() {
  busy.value = true;
  error.value = "";
  try {
    await props.setShared(!props.enabled);
  } catch (e) {
    error.value = e.message || "Could not change sharing.";
  } finally {
    busy.value = false;
  }
}

async function copy() {
  try {
    await navigator.clipboard.writeText(props.url);
    copied.value = true;
    setTimeout(() => (copied.value = false), 1500);
  } catch {
    error.value = "Copy failed. Select the link and copy it.";
  }
}
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-end md:items-center justify-center md:p-4">
    <div class="absolute inset-0 bg-black/40" @click="emit('close')" />
    <div class="relative bg-white w-full md:max-w-md rounded-t-2xl md:rounded-2xl shadow-2xl p-5 space-y-4">
      <div class="flex items-start justify-between gap-3">
        <div>
          <div class="text-[10px] font-black uppercase tracking-widest text-rose-700">Public link</div>
          <div class="font-bold text-ink-900">{{ title }}</div>
        </div>
        <button class="text-ink-400 hover:text-ink-700" aria-label="Close" @click="emit('close')">✕</button>
      </div>
      <p class="text-xs text-ink-500">
        Anyone with the link can view this {{ kind }}'s lyrics and chords without signing in, which is handy for guest musicians.
        Turning it off stops the link working.
      </p>
      <label class="flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl ring-1 ring-ink-200">
        <span class="text-sm font-semibold text-ink-800">Share with a link</span>
        <button
          role="switch"
          :aria-checked="enabled"
          :disabled="busy"
          class="relative w-11 h-6 rounded-full transition"
          :class="enabled ? 'bg-rose-600' : 'bg-ink-200'"
          @click="toggle"
        >
          <span class="absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white shadow transition" :class="enabled ? 'translate-x-5' : ''" />
        </button>
      </label>
      <div v-if="enabled && url" class="flex gap-2">
        <input :value="url" readonly class="flex-1 min-w-0 px-3 py-2 bg-ink-50 border border-ink-200 rounded-lg text-xs text-ink-700" @focus="$event.target.select()" />
        <button class="px-3 py-2 text-xs font-bold bg-rose-600 text-white rounded-lg hover:bg-rose-700" @click="copy">{{ copied ? "Copied" : "Copy" }}</button>
      </div>
      <div v-if="error" class="text-xs text-rose-700">{{ error }}</div>
    </div>
  </div>
</template>
