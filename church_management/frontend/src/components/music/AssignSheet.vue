<script setup>
/** Leader: pick who plays a role at one service. Candidates come ranked by the auto-assign rules. */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate, fmtTime, KIND_LABELS } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const props = defineProps({ item: { type: Object, required: true } }); // {date, service, time, role, slot_no, label, member, guest, led_by}
const emit = defineEmits(["close", "done"]);
const API = "church_management.api.music_schedule.";
// Extra duties go to someone already in this service's lineup.
const EXTRA = {
  Devotion: "Devotion goes to someone already in this lineup — the worship leader included.",
  Laptop: "The laptop goes to one of this lineup's backup singers; everyone else is holding an instrument.",
};

const list = ref([]);
const loading = ref(true);
const busy = ref("");
const q = ref("");
const showAll = ref(false);

onMounted(async () => {
  try {
    const r = await call(API + "slot_candidates", { sunday_date: props.item.date, service_time: props.item.service, music_role: props.item.role, slot_no: props.item.slot_no || 1 });
    list.value = r.candidates || [];
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
});

const shown = computed(() => {
  const s = q.value.trim().toLowerCase();
  let l = list.value.filter((c) => !s || c.full_name.toLowerCase().includes(s));
  if (!showAll.value && !s) l = l.filter((c) => c.eligible || c.member === props.item.member);
  return l;
});
const hidden = computed(() => list.value.filter((c) => !c.eligible && c.member !== props.item.member).length);
const best = computed(() => list.value.find((c) => c.eligible)?.member);

// Someone without an account, on a Sunday another department leads.
const guest = ref(props.item.guest || "");
async function pick(member, guestName = "") {
  busy.value = member || guestName || "clear";
  try {
    await call(API + "assign_slot", { sunday_date: props.item.date, service_time: props.item.service, music_role: props.item.role, slot_no: props.item.slot_no || 1, member: member || "", guest_name: guestName });
    toast(guestName ? { title: `${guestName} on ${props.item.role}` } : member ? { title: `${list.value.find((c) => c.member === member)?.full_name} on ${props.item.role}` } : { title: "Slot cleared", tone: "info" });
    emit("done");
    emit("close");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = "";
  }
}
</script>

<template>
  <MusicSheet
    :eyebrow="`${fmtDate(item.date)} · ${item.service} ${fmtTime(item.time)}`"
    :title="`Who plays ${item.label || item.role}?`"
:subtitle="EXTRA[item.role] || 'Ranked: rested first, then shortest streak, fewest slots this month, preferred role and reliability.'"
    @close="emit('close')"
  >
    <form v-if="item.led_by" class="mb-4 rounded-2xl bg-sky-50 p-3 ring-1 ring-sky-200" @submit.prevent="guest.trim() && pick('', guest.trim())">
      <label class="mb-1 block text-xs font-semibold text-sky-900" for="guest-name">Someone from {{ item.led_by }} (no account needed)</label>
      <div class="flex gap-2">
        <input id="guest-name" v-model="guest" class="cm-field min-w-0 flex-1" maxlength="100" placeholder="Type their name" />
        <button class="shrink-0 rounded-xl bg-sky-700 px-4 text-sm font-bold text-white hover:bg-sky-800 disabled:opacity-50" :disabled="!guest.trim() || !!busy">Save</button>
      </div>
    </form>
    <input v-model="q" class="cm-field" placeholder="Search the team…" />

    <div v-if="loading" class="py-10 text-center text-sm text-stone-500">Ranking the team…</div>
    <p v-else-if="!list.length" class="mt-4 rounded-2xl bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200">
      <template v-if="EXTRA[item.role]">Nobody is in this lineup yet who can take {{ item.role }}. Fill the lineup first.</template>
      <template v-else>Nobody on the team plays {{ item.role }} yet. Add the role to someone in Team & KPIs.</template>
    </p>
    <ul v-else class="mt-3 space-y-1.5">
      <li v-for="c in shown" :key="c.member">
        <button
          class="flex w-full items-center gap-3 rounded-2xl p-3 text-left ring-1 transition disabled:cursor-not-allowed"
          :class="[
            c.member === item.member ? 'bg-rose-50 ring-rose-300' : c.eligible ? 'bg-white ring-stone-200 hover:ring-rose-300 hover:shadow-sm' : 'bg-stone-50 ring-stone-100 opacity-60',
          ]"
          :disabled="!c.eligible || !!busy || c.member === item.member"
          @click="pick(c.member)"
        >
          <MusicAvatar :id="c.member" :name="c.full_name" :src="c.image || ''" :size="38" />
          <span class="min-w-0 flex-1">
            <span class="flex flex-wrap items-center gap-1.5">
              <span class="text-sm font-semibold text-stone-900">{{ c.full_name }}</span>
              <span v-if="c.member === best && c.member !== item.member" class="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-bold text-white">Best pick</span>
              <span v-if="c.member === item.member" class="rounded-full bg-rose-700 px-2 py-0.5 text-[10px] font-bold text-white">Current</span>
              <span v-if="c.preferred" class="text-amber-500" title="Preferred role">★</span>
            </span>
            <span class="mt-0.5 flex flex-wrap gap-x-2 text-xs text-stone-500">
              <template v-if="EXTRA[item.role]">
                <span v-if="c.busy" class="font-semibold text-stone-600">Already has {{ item.role }}</span>
                <span v-else-if="c.not_allowed" class="font-semibold text-stone-600">Not a backup singer here — on {{ c.lineup_roles.join(", ") }}</span>
                <template v-else>
                  <span>On {{ c.lineup_roles.join(", ") }}</span>
                  <span v-if="c.plays" class="text-emerald-700">Usually does {{ item.role }}</span>
                </template>
              </template>
              <span v-else-if="c.not_worship_leader" class="font-semibold text-stone-600">Not a Worship Leader — the administrator grants that</span>
              <span v-else-if="c.unavailable" class="font-semibold text-rose-700">{{ KIND_LABELS[c.unavailable.kind] || "Away" }} until {{ fmtDate(c.unavailable.to_date) }}</span>
              <span v-else-if="c.busy" class="font-semibold text-stone-600">Already on this service</span>
              <template v-else>
                <span :class="c.needs_rest ? 'font-semibold text-amber-700' : 'text-emerald-700'">{{ c.needs_rest ? "Needs rest" : "Rested" }}</span>
                <span>{{ c.streak }} in a row</span>
                <span>{{ c.month_load }} this month</span>
                <span>{{ c.reliability }}% reliable</span>
              </template>
            </span>
          </span>
          <span v-if="busy === c.member" class="h-4 w-4 animate-spin rounded-full border-2 border-rose-200 border-t-rose-700" />
        </button>
      </li>
    </ul>
    <button v-if="hidden && !showAll && !q" class="mt-3 text-xs font-semibold text-stone-500 hover:text-stone-800" @click="showAll = true">
      Show {{ hidden }} unavailable or busy
    </button>

    <template #footer>
      <button
        v-if="item.member || item.guest"
        class="mr-auto rounded-xl px-3 py-2.5 text-sm font-semibold text-rose-700 hover:bg-rose-50"
        :disabled="!!busy"
        @click="pick('')"
      >Clear slot</button>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="emit('close')">Done</button>
    </template>
  </MusicSheet>
</template>
