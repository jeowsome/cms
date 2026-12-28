<script setup>
/** Member: my serving cadence (last 12 services) and the team's workload balance. */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toastError } from "@/composables/useMusicToasts";
import { fmtDate } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import InfoTip from "@/components/music/InfoTip.vue";
import HeatStrip from "@/components/music/HeatStrip.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const data = ref(null);
const loading = ref(true);
onMounted(async () => {
  try {
    data.value = await call("church_management.api.music_schedule.get_my_dashboard");
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
});

const stats = computed(() => data.value?.stats || {});
const history = computed(() => stats.value.history || []);
const served = computed(() => history.value.filter((h) => h.served).length);
const team = computed(() => data.value?.team || []);
const restCount = computed(() => team.value.filter((t) => t.needs_rest).length);
</script>

<template>
  <div class="min-h-full bg-[#f5f2ed]">
    <MusicHeader title="Serving rhythm" subtitle="Balance serving with rest" />

    <div v-if="loading" class="mx-auto max-w-5xl space-y-4 p-4 md:p-6"><Skeleton class="h-48 rounded-3xl" /><Skeleton class="h-72 rounded-3xl" /></div>

    <div v-else-if="data?.member" class="mx-auto max-w-5xl space-y-5 p-4 md:p-6">
      <section class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80 md:p-6">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div class="flex items-center gap-2">
              <h2 class="font-display text-lg font-bold text-stone-900">Your last 12 services</h2>
              <InfoTip title="Reading the heatmap">
                <p>Each block is one service, oldest on the left. Green = you served (light for morning, dark for evening). Grey = you rested.</p>
                <p>Missed services you were scheduled for count as rested.</p>
              </InfoTip>
            </div>
            <p class="mt-1 text-sm text-stone-500">Served {{ served }} of the last {{ history.length }} · {{ stats.streak || 0 }} in a row right now</p>
          </div>
          <span
            class="inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-bold ring-1"
            :class="stats.needs_rest ? 'bg-amber-50 text-amber-800 ring-amber-200' : 'bg-emerald-50 text-emerald-800 ring-emerald-200'"
          >
            <span class="h-2 w-2 rounded-full" :class="stats.needs_rest ? 'animate-pulse bg-amber-500' : 'bg-emerald-500'" />
            {{ stats.needs_rest ? "Needs rest" : "Fresh" }}
          </span>
        </div>
        <div class="mt-5"><HeatStrip :history="history" /></div>
        <div class="mt-2 flex justify-between text-[11px] font-medium text-stone-500">
          <span>{{ history[0] ? fmtDate(history[0].date, { month: "short", day: "numeric" }) : "" }}</span>
          <span>Most recent</span>
        </div>
        <p v-if="stats.needs_rest" class="mt-4 rounded-2xl bg-amber-50 p-3 text-sm text-amber-900 ring-1 ring-amber-200">
          You've served a lot lately. Auto-assign will give rested teammates priority so you can take a break — thank you for your faithfulness!
        </p>
      </section>

      <section class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80 md:p-6">
        <div class="flex items-center gap-2">
          <h2 class="font-display text-lg font-bold text-stone-900">Team rest radar</h2>
          <InfoTip title="Team workload">
            <p>Bars show how many of the last 6 services each teammate served. Anyone at {{ data.threshold }} in a row, or 5 of 6, is flagged to rest.</p>
          </InfoTip>
        </div>
        <p class="mt-1 text-sm text-stone-500">{{ restCount ? `${restCount} teammate${restCount > 1 ? "s" : ""} could use a break` : "Everyone's workload looks healthy" }}</p>
        <ul class="mt-4 space-y-2.5">
          <li v-for="t in team" :key="t.name" class="flex items-center gap-3">
            <MusicAvatar :id="t.name" :name="t.full_name" :src="t.image || ''" :size="30" />
            <span class="w-32 truncate text-sm font-semibold text-stone-800 sm:w-44" :class="t.name === data.member.name ? 'text-rose-800' : ''">{{ t.name === data.member.name ? "You" : t.full_name }}</span>
            <span class="flex flex-1 gap-1">
              <span v-for="i in 6" :key="i" class="h-2.5 flex-1 rounded-full" :class="i <= t.recent_load ? (t.needs_rest ? 'bg-amber-500' : 'bg-emerald-500') : 'bg-stone-100'" />
            </span>
            <span class="w-20 text-right text-xs font-semibold" :class="t.needs_rest ? 'text-amber-700' : 'text-stone-500'">{{ t.needs_rest ? "Needs rest" : `${t.recent_load}/6` }}</span>
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
