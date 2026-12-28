<script setup>
/**
 * Administrator: switch this browser to another account to see the app as they
 * do and act for them. They are not notified; the switch goes to the Activity
 * Log and edits are stamped "impersonated by Administrator" in their history.
 */
import { onMounted, ref, watch } from "vue";
import { call } from "@/composables/useFrappeApi";
import MusicSheet from "@/components/music/MusicSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const emit = defineEmits(["close"]);
const API = "church_management.api.admin.";
const q = ref("");
const users = ref([]);
const loading = ref(true);
const busy = ref("");
const error = ref("");

async function search() {
  loading.value = true;
  try {
    users.value = (await call(API + "list_viewable_users", { search: q.value })) || [];
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}
let t = null;
watch(q, () => {
  clearTimeout(t);
  t = setTimeout(search, 250);
});
onMounted(search);

async function pick(u) {
  busy.value = u.name;
  error.value = "";
  try {
    await call(API + "view_as", { user: u.name });
    // Fresh start as that account: their home page, nothing cached from before.
    window.location.hash = "#/login";
    window.location.reload();
  } catch (e) {
    error.value = e.message || "Could not switch.";
    busy.value = "";
  }
}
</script>

<template>
  <MusicSheet eyebrow="Administrator" title="View as another account" subtitle="See the app exactly as they do and act on their behalf. They won't be notified." @close="emit('close')">
    <input v-model="q" class="cm-field" placeholder="Search name or email" />
    <p v-if="error" class="mt-2 rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-800">{{ error }}</p>
    <div v-if="loading && !users.length" class="py-8 text-center text-sm text-stone-500">Loading accounts…</div>
    <ul v-else class="mt-3 space-y-1.5">
      <li v-for="u in users" :key="u.name">
        <button
          class="flex w-full items-center gap-3 rounded-2xl p-3 text-left ring-1 ring-stone-200 transition hover:ring-rose-300 hover:shadow-sm disabled:opacity-60"
          :disabled="!!busy"
          @click="pick(u)"
        >
          <MusicAvatar :id="u.name" :name="u.full_name || u.name" :src="u.user_image || ''" :size="38" />
          <span class="min-w-0 flex-1">
            <span class="block truncate text-sm font-semibold text-stone-900">{{ u.full_name || u.name }}</span>
            <span class="block truncate text-xs text-stone-500">{{ u.name }}</span>
            <span v-if="u.roles.length" class="mt-1 flex flex-wrap gap-1">
              <span v-for="r in u.roles" :key="r" class="rounded-full bg-stone-100 px-2 py-0.5 text-[10px] font-semibold text-stone-600">{{ r }}</span>
            </span>
          </span>
          <span v-if="busy === u.name" class="h-4 w-4 animate-spin rounded-full border-2 border-rose-200 border-t-rose-700" />
          <span v-else class="text-xs font-bold text-rose-700">View as</span>
        </button>
      </li>
      <li v-if="!users.length && !loading" class="py-6 text-center text-sm text-stone-500">No accounts match.</li>
    </ul>
  </MusicSheet>
</template>
