<script setup>
/** Decline a slot: previews who would fill in automatically before confirming. */
import { onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate, fmtTime } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const props = defineProps({ item: { type: Object, required: true } }); // {row_name, date, service, time, role}
const emit = defineEmits(["close", "done", "swap"]);
const API = "church_management.api.music_schedule.";

const preview = ref(null);
const loading = ref(true);
const reason = ref("");
const busy = ref(false);
const REASONS = ["Out of town", "Sick", "Work / school", "Family matter"];

onMounted(async () => {
  try {
    preview.value = await call(API + "preview_decline", { row_name: props.item.row_name });
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
});

async function confirm() {
  busy.value = true;
  try {
    const r = await call(API + "decline_slot", { row_name: props.item.row_name, reason: reason.value });
    toast(
      r.filled_by
        ? { title: `${r.filled_by.full_name} is filling in`, body: "Thanks for letting the team know early." }
        : { title: "Slot opened", body: "Nobody was free, so the leaders were alerted to assign someone.", tone: "warning" },
    );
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
  <MusicSheet
:eyebrow="item.extra ? 'Hand back a duty' : 'Decline slot'"
    :title="`${item.role} · ${fmtDate(item.date)}`"
    :subtitle="`${item.service} service, ${fmtTime(item.time)}`"
    @close="emit('close')"
  >
    <div class="rounded-2xl p-4 ring-1" :class="loading ? 'bg-stone-50 ring-stone-100' : preview?.candidate ? 'bg-violet-50/70 ring-violet-200' : 'bg-amber-50 ring-amber-200'">
      <div v-if="loading" class="flex items-center gap-3 text-sm text-stone-500">
        <span class="h-4 w-4 animate-spin rounded-full border-2 border-stone-300 border-t-stone-600" />
        Looking for someone who plays {{ item.role }}…
      </div>
      <template v-else-if="preview?.candidate">
        <p class="text-[11px] font-bold uppercase tracking-[0.12em] text-violet-700">Auto fill-in</p>
        <div class="mt-2 flex items-center gap-3">
          <MusicAvatar :id="preview.candidate.member" :name="preview.candidate.full_name" :src="preview.candidate.image || ''" :size="40" />
          <div class="min-w-0">
            <p class="font-semibold text-stone-900">{{ preview.candidate.full_name }} takes {{ item.extra ? item.role : "your slot" }}</p>
            <p class="text-xs text-stone-600">
              <template v-if="item.extra">Already in this lineup{{ (preview.candidate.lineup_roles || []).length ? ` as ${preview.candidate.lineup_roles.join(", ")}` : "" }}</template>
              <template v-else>Plays {{ item.role }} · {{ preview.candidate.streak ? `${preview.candidate.streak} in a row lately` : "rested" }} · {{ preview.candidate.reliability }}% reliable</template>
            </p>
          </div>
        </div>
        <p class="mt-3 text-xs text-stone-600">They get a notification to accept. You can still swap with someone specific instead.</p>
      </template>
      <template v-else>
        <p class="text-[11px] font-bold uppercase tracking-[0.12em] text-amber-800">No automatic fill-in</p>
        <p class="mt-1 text-sm text-stone-700">
          {{ !preview?.auto_fill ? "Auto fill-in is off." : item.extra ? `Nobody else in this lineup can take ${item.role}.` : `Nobody else who plays ${item.role} is free that day.` }}
          The slot will open and the leaders will be alerted.
        </p>
      </template>
    </div>

    <p v-if="!item.extra && (item.extras || []).length" class="mt-3 rounded-xl bg-stone-50 px-3 py-2 text-[13px] text-stone-600 ring-1 ring-[#E7E2D8]">
      Your {{ item.extras.map((x) => x.role).join(" and ") }} duty for this service goes back to the team too.
    </p>

    <div class="mt-4">
      <span class="mb-1.5 block text-xs font-semibold text-stone-600">Reason (optional)</span>
      <div class="mb-2 flex flex-wrap gap-1.5">
        <button
          v-for="r in REASONS" :key="r" type="button"
          class="rounded-full px-3 py-1.5 text-xs font-semibold ring-1 transition"
          :class="reason === r ? 'bg-stone-900 text-white ring-stone-900' : 'bg-white text-stone-600 ring-stone-200 hover:ring-stone-300'"
          @click="reason = reason === r ? '' : r"
        >{{ r }}</button>
      </div>
      <textarea v-model="reason" rows="2" class="cm-field h-auto py-2.5" placeholder="Let the leaders know why…" />
    </div>

    <template #footer>
      <button class="mr-auto rounded-xl px-3 py-2.5 text-sm font-semibold text-sky-700 hover:bg-sky-50" @click="emit('swap'); emit('close')">Swap instead</button>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="emit('close')">{{ item.extra ? "Keep it" : "Keep slot" }}</button>
      <button
        class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
        :disabled="busy || loading"
        @click="confirm"
      >
        <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        Decline
      </button>
    </template>
  </MusicSheet>
</template>
