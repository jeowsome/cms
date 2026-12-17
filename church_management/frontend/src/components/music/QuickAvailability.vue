<script setup>
/** Tell the leaders you're away: a date range ("away until") or one blocked date. */
import { computed, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate, todayISO } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";

const props = defineProps({
  member: { type: String, required: true },
  memberName: { type: String, default: "" },
  forLeader: { type: Boolean, default: false },
});
const emit = defineEmits(["close", "saved"]);

const mode = ref("range"); // range | day
const from = ref(todayISO());
const to = ref("");
const day = ref("");
const kind = ref("vacation");
const reason = ref("");
const busy = ref(false);

const KINDS = [
  { id: "vacation", label: "Away / trip" },
  { id: "medical", label: "Sick / medical" },
  { id: "event", label: "Other commitment" },
  { id: "suspended", label: "Taking a break" },
];

const valid = computed(() => (mode.value === "day" ? !!day.value : !!from.value && !!to.value && to.value >= from.value));
const summary = computed(() => {
  if (mode.value === "day") return day.value ? `Skip ${fmtDate(day.value)}` : "";
  if (!valid.value) return "";
  return `Skip every service from ${fmtDate(from.value)} to ${fmtDate(to.value)}`;
});

async function save() {
  if (!valid.value) return;
  busy.value = true;
  try {
    await call("church_management.api.music_team.create_unavailability", {
      member: props.member,
      from_date: mode.value === "day" ? day.value : from.value,
      to_date: mode.value === "day" ? day.value : to.value,
      kind: kind.value,
      reason: reason.value,
    });
    toast({ title: "Availability saved", body: "Auto-assign will skip these dates." });
    emit("saved");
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
    eyebrow="Availability"
    :title="forLeader ? `Mark ${memberName} away` : 'When can\'t you serve?'"
    subtitle="Auto-assign and fill-ins skip these dates. Slots you already have stay — decline them from your schedule."
    size="sm"
    @close="emit('close')"
  >
    <div class="grid grid-cols-2 gap-1 rounded-xl bg-stone-100 p-1 text-sm font-semibold">
      <button class="rounded-lg py-2 transition" :class="mode === 'range' ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500'" @click="mode = 'range'">Date range</button>
      <button class="rounded-lg py-2 transition" :class="mode === 'day' ? 'bg-white text-stone-900 shadow-sm' : 'text-stone-500'" @click="mode = 'day'">One date</button>
    </div>

    <div v-if="mode === 'range'" class="mt-4 grid grid-cols-2 gap-3">
      <label class="block">
        <span class="mb-1 block text-xs font-semibold text-stone-600">From</span>
        <input v-model="from" type="date" :min="todayISO()" class="cm-field" />
      </label>
      <label class="block">
        <span class="mb-1 block text-xs font-semibold text-stone-600">Until</span>
        <input v-model="to" type="date" :min="from || todayISO()" class="cm-field" />
      </label>
    </div>
    <label v-else class="mt-4 block">
      <span class="mb-1 block text-xs font-semibold text-stone-600">Date</span>
      <input v-model="day" type="date" :min="todayISO()" class="cm-field" />
    </label>

    <div class="mt-4">
      <span class="mb-1.5 block text-xs font-semibold text-stone-600">Reason</span>
      <div class="flex flex-wrap gap-1.5">
        <button
          v-for="k in KINDS" :key="k.id" type="button"
          class="rounded-full px-3 py-1.5 text-xs font-semibold ring-1 transition"
          :class="kind === k.id ? 'bg-stone-900 text-white ring-stone-900' : 'bg-white text-stone-600 ring-stone-200 hover:ring-stone-300'"
          @click="kind = k.id"
        >{{ k.label }}</button>
      </div>
      <input v-model="reason" placeholder="Note for the leaders (optional)" class="cm-field mt-2" />
    </div>

    <p v-if="summary" class="mt-4 rounded-xl bg-rose-50 px-3 py-2 text-[13px] font-medium text-rose-800">{{ summary }}</p>

    <template #footer>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="emit('close')">Cancel</button>
      <button
        class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
        :disabled="!valid || busy"
        @click="save"
      >
        <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        Save
      </button>
    </template>
  </MusicSheet>
</template>
