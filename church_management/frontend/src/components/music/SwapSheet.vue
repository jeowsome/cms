<script setup>
/** Ask a specific teammate (same role, free that day) to take a slot. */
import { onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const props = defineProps({
  item: { type: Object, required: true }, // {date, service, role}
  member: { type: String, required: true },
});
const emit = defineEmits(["close", "done"]);

const candidates = ref([]);
const loading = ref(true);
const picked = ref(null);
const reason = ref("");
const busy = ref(false);

onMounted(async () => {
  try {
    candidates.value = (await call("church_management.api.music_team.list_swap_candidates", {
      sunday_date: props.item.date, service_time: props.item.service,
      music_role: props.item.role, exclude_member: props.member,
    })) || [];
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
});

async function send() {
  busy.value = true;
  try {
    await call("church_management.api.music_team.request_swap", {
      sunday_date: props.item.date, service_time: props.item.service, music_role: props.item.role,
      from_member: props.member, to_member: picked.value, reason: reason.value,
    });
    toast({ title: "Swap request sent", body: "The slot moves once they accept." });
    emit("done");
    emit("close");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <MusicSheet eyebrow="Swap" :title="`Who can take ${item.role}?`" :subtitle="`${fmtDate(item.date)} · ${item.service} service`" @close="emit('close')">
    <div v-if="loading" class="py-8 text-center text-sm text-stone-500">Finding teammates…</div>
    <p v-else-if="!candidates.length" class="rounded-2xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200">
      Nobody else who plays {{ item.role }} is free that day. Decline instead and the leaders will find someone.
    </p>
    <div v-else class="space-y-1.5">
      <button
        v-for="m in candidates" :key="m.name"
        class="flex w-full items-center gap-3 rounded-2xl p-3 text-left ring-1 transition"
        :class="picked === m.name ? 'bg-sky-50 ring-sky-300' : 'bg-white ring-stone-200 hover:ring-stone-300'"
        @click="picked = m.name"
      >
        <MusicAvatar :id="m.name" :name="m.full_name" :src="m.image || ''" :size="36" />
        <span class="flex-1 text-sm font-semibold text-stone-900">{{ m.full_name }}</span>
        <span class="flex h-5 w-5 items-center justify-center rounded-full ring-2" :class="picked === m.name ? 'bg-sky-600 ring-sky-600' : 'ring-stone-300'">
          <svg v-if="picked === m.name" class="h-3 w-3 text-white" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
        </span>
      </button>
      <input v-model="reason" class="cm-field mt-3" placeholder="Message (optional)" />
    </div>
    <template #footer>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="emit('close')">Cancel</button>
      <button
        class="inline-flex items-center gap-2 rounded-xl bg-sky-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-sky-800 disabled:opacity-50"
        :disabled="!picked || busy"
        @click="send"
      >
        <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        Send request
      </button>
    </template>
  </MusicSheet>
</template>
