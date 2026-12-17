<script setup>
/** Shown while the Administrator is viewing the app as someone else. */
import { ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useSessionStore } from "@/stores/session";

const session = useSessionStore();
const busy = ref(false);

async function back() {
  busy.value = true;
  try {
    await call("church_management.api.admin.stop_viewing_as");
    window.location.hash = "#/login";
    window.location.reload();
  } catch {
    busy.value = false;
  }
}
</script>

<template>
  <div
    v-if="session.impersonatedBy"
    class="flex shrink-0 items-center gap-3 bg-amber-400 px-4 py-2 text-sm text-amber-950"
    role="status"
  >
    <svg class="h-4 w-4 shrink-0" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M2.036 12.322a1.012 1.012 0 0 1 0-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178Z" /><path stroke-linecap="round" stroke-linejoin="round" d="M15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" /></svg>
    <p class="min-w-0 flex-1 truncate">
      Viewing as <b>{{ session.user }}</b> — anything you do is done as them.
    </p>
    <button
      class="shrink-0 rounded-lg bg-amber-950 px-3 py-1.5 text-xs font-bold text-amber-50 hover:bg-black disabled:opacity-60"
      :disabled="busy"
      @click="back"
    >{{ busy ? "Switching…" : "Back to Administrator" }}</button>
  </div>
</template>
