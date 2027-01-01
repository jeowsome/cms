<script setup>
/**
 * Every published lineup, for the whole team, including services you're not
 * on. An open spot that matches your skills can be taken here; the leaders
 * are told. (Leaders plan lineups on their own page, MusicLineup.)
 */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { toast, toastError } from "@/composables/useMusicToasts";
import { dayNum, fmtDate, fmtLongDate, fmtPractice, fmtTime, monthShort, relDays } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";
import MusicSheet from "@/components/music/MusicSheet.vue";
import SetlistPeek from "@/components/music/SetlistPeek.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import SlotStatus from "@/components/music/SlotStatus.vue";
import TeamActivities from "@/components/music/TeamActivities.vue";

const API = "church_management.api.music_lineups.";
const data = ref(null);
const loading = ref(true);
const onlyOpen = ref(false);
const taking = ref(null); // { svc, slot }
const busy = ref(false);

async function load() {
  try {
    data.value = await call(API + "get_lineups");
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(load);
let timer = null;
useRealtime("music_team_event", () => {
  clearTimeout(timer);
  timer = setTimeout(load, 500);
});

const openForMe = computed(() => data.value?.open_for_me || 0);
const days = computed(() => {
  const out = [];
  for (const s of data.value?.services || []) {
    if (onlyOpen.value && !s.slots.some((x) => x.can_take)) continue;
    let d = out[out.length - 1];
    if (d?.date !== s.date) out.push((d = { date: s.date, services: [] }));
    d.services.push(s);
  }
  return out;
});

async function take() {
  const { svc, slot } = taking.value;
  busy.value = true;
  try {
    await call(API + "volunteer", { sunday_date: svc.date, service_time: svc.service, music_role: slot.role, slot_no: slot.slot_no });
    toast({ title: "Thank you for serving!", body: `${slot.label} · ${fmtDate(svc.date)} ${svc.service}. It's on My schedule now.` });
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = false;
    taking.value = null;
    await load();
    if (!openForMe.value) onlyOpen.value = false;
  }
}
</script>

<template>
  <div class="min-h-full bg-[#F7F5F0]">
    <MusicHeader title="Team lineups" subtitle="Every upcoming service, and the spots still open" />

    <div v-if="loading" class="mx-auto max-w-6xl space-y-4 p-4 md:p-6">
      <Skeleton v-for="i in 3" :key="i" class="h-72 rounded-3xl" />
    </div>

    <div v-else-if="data" class="mx-auto max-w-6xl space-y-4 p-4 pb-24 md:p-6 lg:pb-10">
      <TeamActivities />

      <div v-if="data.services.length" class="flex flex-wrap items-center gap-2">
        <div class="flex gap-1.5" role="group" aria-label="Filter lineups">
          <button
            v-for="f in [{ on: false, label: 'All lineups' }, { on: true, label: `Spots you can fill (${openForMe})` }]" :key="f.label"
            class="min-h-[40px] rounded-full px-4 text-sm font-semibold transition disabled:opacity-60"
            :class="onlyOpen === f.on ? 'bg-stone-900 text-white' : 'bg-white text-stone-700 ring-1 ring-[#E7E2D8] hover:ring-stone-300'"
            :aria-pressed="onlyOpen === f.on"
            :disabled="f.on && !openForMe"
            @click="onlyOpen = f.on"
          >{{ f.label }}</button>
        </div>
        <RouterLink to="/music/availability" class="text-sm font-semibold text-stone-500 hover:text-[#A91038]">Update my skills →</RouterLink>
      </div>

      <section v-for="day in days" :key="day.date" class="overflow-hidden rounded-3xl bg-white ring-1 ring-[#E7E2D8]">
        <div class="flex items-center gap-3 border-b border-stone-100 p-4">
          <span class="flex h-14 w-14 shrink-0 flex-col items-center justify-center rounded-2xl bg-rose-50 text-rose-800">
            <span class="text-[10px] font-bold tracking-[0.14em] opacity-80">{{ monthShort(day.date) }}</span>
            <span class="font-display text-2xl font-extrabold leading-none">{{ dayNum(day.date) }}</span>
          </span>
          <div class="min-w-0">
            <h2 class="font-display text-base font-bold text-stone-900">{{ fmtLongDate(day.date) }}</h2>
            <p class="text-[13px] text-stone-500">{{ relDays(day.date) }}</p>
          </div>
        </div>
        <div class="grid grid-cols-1 divide-y divide-stone-100 lg:divide-x lg:divide-y-0" :class="day.services.length > 1 ? 'lg:grid-cols-2' : ''">
          <div v-for="svc in day.services" :key="svc.key" class="min-w-0 space-y-3 p-4">
            <div class="flex items-center justify-between gap-2">
              <p class="flex items-baseline gap-2">
                <span class="font-display text-base font-bold text-stone-900">{{ svc.service }}</span>
                <span class="text-[13px] text-stone-500">{{ fmtTime(svc.time) }}</span>
              </p>
              <span v-if="svc.on_it" class="rounded-full bg-rose-50 px-2.5 py-0.5 text-[11px] font-semibold text-rose-800 ring-1 ring-inset ring-rose-200">You're on this</span>
            </div>
            <p v-if="svc.practice_datetime" class="text-[13px] text-stone-600">
              Practice {{ fmtPractice(svc.practice_datetime) }}<template v-if="svc.practice_location"> · {{ svc.practice_location }}</template>
            </p>
            <p v-if="svc.worship_leader_notes" class="whitespace-pre-line rounded-2xl bg-[#faf6f0] p-3 text-[13px] text-stone-700 ring-1 ring-[#efe6d8]">{{ svc.worship_leader_notes }}</p>
            <p v-if="svc.led_by" class="rounded-2xl bg-sky-50 px-3 py-2 text-[13px] font-semibold text-sky-900 ring-1 ring-sky-200">Led by {{ svc.led_by }}</p>
            <ul class="divide-y divide-stone-100">
              <li v-for="sl in svc.slots" :key="sl.role + sl.slot_no" class="flex min-h-[48px] items-center gap-2.5 py-1.5">
                <MusicAvatar v-if="sl.member" :id="sl.member" :name="sl.member_name" :src="sl.image || ''" :size="30" />
                <MusicAvatar v-else-if="sl.guest" :id="sl.guest" :name="sl.guest" :size="30" />
                <span v-else class="flex h-[30px] w-[30px] shrink-0 items-center justify-center rounded-full border-2 border-dashed border-stone-300 text-stone-400" aria-hidden="true">+</span>
                <span class="min-w-0 flex-1 leading-tight">
                  <span class="block text-[11px] font-bold uppercase tracking-wide text-stone-500">{{ sl.label }}</span>
                  <span v-if="sl.member" class="block truncate text-sm font-semibold text-stone-900">{{ sl.is_me ? "You" : sl.member_name }}</span>
                  <span v-else-if="sl.guest" class="block truncate text-sm font-semibold text-stone-900">{{ sl.guest }}</span>
                  <span v-else class="block text-[13px] text-stone-500"><b class="font-semibold text-stone-700">Open</b><template v-if="!sl.can_take"> · {{ sl.why_not }}</template></span>
                </span>
                <SlotStatus v-if="sl.member" :status="sl.status" size="xs" />
                <button
                  v-else-if="sl.can_take"
                  class="min-h-[40px] shrink-0 rounded-full bg-[#0E9F6E] px-4 text-sm font-bold text-white shadow-sm hover:brightness-95"
                  :aria-label="`Volunteer for ${sl.label}, ${fmtDate(svc.date)} ${svc.service}`"
                  @click="taking = { svc, slot: sl }"
                >Volunteer</button>
              </li>
            </ul>
            <div>
              <p class="mb-1.5 text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Songs</p>
              <SetlistPeek :setlist="svc.setlist" :songs-text="svc.songs_text" compact />
            </div>
          </div>
        </div>
      </section>

      <div v-if="!data.services.length" class="rounded-3xl border-2 border-dashed border-stone-300 p-10 text-center">
        <p class="font-semibold text-stone-700">No lineups published yet</p>
        <p class="mt-1 text-sm text-stone-500">They appear here when the leaders release the next rotation.</p>
      </div>
    </div>

    <MusicSheet
      v-if="taking" eyebrow="Volunteer" size="sm"
      :title="`Take ${taking.slot.label}?`"
      :subtitle="`${fmtLongDate(taking.svc.date)} · ${taking.svc.service}, ${fmtTime(taking.svc.time)}`"
      @close="taking = null"
    >
      <p v-if="taking.svc.practice_datetime" class="text-sm text-stone-700">Practice: {{ fmtPractice(taking.svc.practice_datetime) }}<template v-if="taking.svc.practice_location"> · {{ taking.svc.practice_location }}</template></p>
      <p class="mt-2 text-sm text-stone-600">You'll be on the lineup right away, and the worship leader and music team leaders will be told.</p>
      <template #footer>
        <button class="min-h-[44px] rounded-xl px-4 text-sm font-semibold text-stone-600 hover:bg-stone-100" :disabled="busy" @click="taking = null">Cancel</button>
        <button class="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-[#0E9F6E] px-5 text-sm font-bold text-white shadow-sm hover:brightness-95 disabled:opacity-60" :disabled="busy" @click="take">
          <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
          Yes, I'll serve
        </button>
      </template>
    </MusicSheet>
  </div>
</template>
