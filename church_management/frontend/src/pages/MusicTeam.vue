<script setup>
/** Leader: the roster with reliability KPIs, rest flags and member management. */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { useSessionStore } from "@/stores/session";
import { toastError } from "@/composables/useMusicToasts";
import { tenure } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import InfoTip from "@/components/music/InfoTip.vue";
import HeatStrip from "@/components/music/HeatStrip.vue";
import HeatLegend from "@/components/music/HeatLegend.vue";
import AddMemberSheet from "@/components/music/AddMemberSheet.vue";
import MemberSheet from "@/components/music/MemberSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const API = "church_management.api.music_schedule.";
const session = useSessionStore();
const members = ref([]);
const roles = ref([]);
const threshold = ref(4);
const loading = ref(true);
const filter = ref("all");
const q = ref("");
const adding = ref(false);
const openName = ref(null);

async function load() {
  try {
    const [k, s] = await Promise.all([call(API + "get_team_kpis"), call(API + "get_rotation_settings")]);
    members.value = k.members || [];
    threshold.value = k.threshold;
    roles.value = s.all_roles || [];
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(load);

let timer = null;
useRealtime("music_team_event", (m) => {
  if (["roles_updated", "attendance_logged", "unavailability_added", "unavailability_removed", "decline_created"].includes(m.action)) {
    clearTimeout(timer);
    timer = setTimeout(load, 400);
  }
});

const FILTERS = [
  { id: "all", label: "Everyone" },
  { id: "top", label: "Top & fill-ins", test: (m) => m.reliability >= 95 || m.filled_in > 0 },
  { id: "declines", label: "Frequent declines", test: (m) => m.rejects >= 2 },
  { id: "late", label: "Late / missed", test: (m) => m.late + m.no_show + m.neglected > 0 },
  { id: "rest", label: "Needs rest", test: (m) => m.needs_rest },
  { id: "away", label: "Away now", test: (m) => m.on_leave },
  { id: "leaders", label: "Leaders", test: (m) => m.is_music_leader || m.is_worship_leader },
  { id: "nologin", label: "No account yet", test: (m) => !m.has_account },
];
const counts = computed(() => Object.fromEntries(FILTERS.map((f) => [f.id, f.test ? members.value.filter(f.test).length : members.value.length])));
const shown = computed(() => {
  const f = FILTERS.find((x) => x.id === filter.value);
  const s = q.value.trim().toLowerCase();
  let list = members.value.filter((m) => (!f?.test || f.test(m)) && (!s || m.full_name.toLowerCase().includes(s) || m.roles.some((r) => r.toLowerCase().includes(s))));
  if (filter.value === "top") list = [...list].sort((a, b) => b.reliability - a.reliability || b.filled_in - a.filled_in);
  if (filter.value === "declines") list = [...list].sort((a, b) => b.rejects - a.rejects);
  if (filter.value === "late") list = [...list].sort((a, b) => b.no_show + b.neglected + b.late - (a.no_show + a.neglected + a.late));
  return list;
});
const avgRel = computed(() => (members.value.length ? Math.round(members.value.reduce((s, m) => s + m.reliability, 0) / members.value.length) : 0));
// Not away today, but with dates away coming up.
const awaySoon = computed(() => members.value.filter((m) => !m.on_leave && (m.unavailability || []).length).length);
const opened = computed(() => members.value.find((m) => m.name === openName.value));
const relCls = (r) => (r >= 90 ? "bg-emerald-500" : r >= 75 ? "bg-amber-500" : "bg-rose-500");
</script>

<template>
  <div class="min-h-full bg-[#f5f2ed]">
    <MusicHeader title="Team & KPIs" :subtitle="`${members.length} members`">
      <button v-if="session.isLeader" class="rounded-xl bg-rose-700 px-4 py-2 text-sm font-bold text-white shadow-sm hover:bg-rose-800" @click="adding = true">+ Add member</button>
    </MusicHeader>

    <div v-if="loading" class="mx-auto max-w-6xl space-y-4 p-4 md:p-6">
      <div class="grid grid-cols-2 gap-3 md:grid-cols-4"><Skeleton v-for="i in 4" :key="i" class="h-24 rounded-2xl" /></div>
      <Skeleton v-for="i in 5" :key="'r' + i" class="h-20 rounded-2xl" />
    </div>

    <div v-else class="mx-auto max-w-6xl space-y-5 p-4 md:p-6">
      <section class="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div class="rounded-2xl bg-white p-4 ring-1 ring-stone-200/80">
          <p class="text-xs font-semibold text-stone-500">Team</p>
          <p class="mt-1 font-display text-2xl font-bold text-stone-900">{{ members.length }}</p>
          <p class="text-xs text-stone-500">{{ members.length - counts.nologin }} with a login · {{ counts.nologin }} without</p>
        </div>
        <div class="rounded-2xl bg-white p-4 ring-1 ring-stone-200/80">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-stone-500">Avg reliability</p>
            <InfoTip title="Reliability score" align="right">
              <p>Starts at 100 for everyone. Last 12 months: −4 per decline, −5 per late arrival, −15 per missed service, +2 per fill-in (max +10).</p>
            </InfoTip>
          </div>
          <p class="mt-1 font-display text-2xl font-bold text-stone-900">{{ avgRel }}%</p>
          <div class="mt-1.5 h-1.5 overflow-hidden rounded-full bg-stone-100"><div class="h-full rounded-full" :class="relCls(avgRel)" :style="{ width: avgRel + '%' }" /></div>
          <p class="mt-1.5 text-xs text-stone-500">{{ counts.late }} with late / missed</p>
        </div>
        <div class="rounded-2xl p-4 ring-1" :class="counts.rest ? 'bg-amber-50 ring-amber-200' : 'bg-white ring-stone-200/80'">
          <p class="text-xs font-semibold text-stone-500">Need rest</p>
          <p class="mt-1 font-display text-2xl font-bold" :class="counts.rest ? 'text-amber-800' : 'text-stone-900'">{{ counts.rest }}</p>
          <p class="text-xs text-stone-500">{{ threshold }} in a row or 5 of 6</p>
        </div>
        <div class="rounded-2xl bg-white p-4 ring-1 ring-stone-200/80">
          <p class="text-xs font-semibold text-stone-500">Away now</p>
          <p class="mt-1 font-display text-2xl font-bold text-stone-900">{{ counts.away }}</p>
          <p class="text-xs text-stone-500">{{ awaySoon ? `${awaySoon} more with dates coming up` : "No dates coming up" }}</p>
        </div>
      </section>

      <section class="flex flex-col gap-3 md:flex-row md:items-center">
        <div class="-mx-4 flex flex-1 gap-1.5 overflow-x-auto px-4 scrollbar-hide md:mx-0 md:flex-wrap md:px-0">
          <button
            v-for="f in FILTERS" :key="f.id"
            class="inline-flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-2 text-[13px] font-semibold ring-1 transition"
            :class="filter === f.id ? 'bg-stone-900 text-white ring-stone-900' : 'bg-white text-stone-600 ring-stone-200 hover:ring-stone-300'"
            @click="filter = f.id"
          >{{ f.label }} <span class="text-[11px] opacity-60">{{ counts[f.id] }}</span></button>
        </div>
        <input v-model="q" class="cm-field md:w-64" placeholder="Search name or role" />
      </section>

      <section class="overflow-hidden rounded-3xl bg-white shadow-sm ring-1 ring-stone-200/80">
        <div class="hidden grid-cols-[minmax(0,2.2fr)_minmax(0,1.3fr)_repeat(4,minmax(0,0.6fr))_minmax(0,1.2fr)] gap-3 border-b border-stone-100 bg-stone-50/80 px-5 py-2.5 text-[11px] font-bold uppercase tracking-wider text-stone-500 lg:grid">
          <span>Member</span><span>Reliability</span><span class="text-center">Declines</span><span class="text-center">Late</span><span class="text-center">Missed</span><span class="text-center">Fill-ins</span><span>Last 12</span>
        </div>
        <button
          v-for="m in shown" :key="m.name"
          class="grid w-full grid-cols-[auto_1fr_auto] items-center gap-3 border-b border-stone-100 px-4 py-3.5 text-left transition last:border-0 hover:bg-rose-50/40 lg:grid-cols-[minmax(0,2.2fr)_minmax(0,1.3fr)_repeat(4,minmax(0,0.6fr))_minmax(0,1.2fr)] lg:px-5"
          @click="openName = m.name"
        >
          <span class="flex min-w-0 items-center gap-3 lg:col-span-1">
            <MusicAvatar :id="m.name" :name="m.full_name" :src="m.image || ''" :size="40" />
            <span class="min-w-0">
              <span class="flex flex-wrap items-center gap-1.5">
                <span class="truncate text-sm font-bold text-stone-900">{{ m.full_name }}</span>
                <span v-if="m.is_music_leader" class="rounded-full bg-rose-700 px-2 py-0.5 text-[10px] font-bold text-white">Music Team Leader</span>
                <span v-if="m.is_worship_leader" class="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-900 ring-1 ring-amber-300">Worship Leader</span>
                <span v-if="m.needs_rest" class="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-800 ring-1 ring-amber-200">Needs rest</span>
                <span v-if="m.on_leave" class="rounded-full bg-stone-100 px-2 py-0.5 text-[10px] font-bold text-stone-600">Away</span>
              </span>
              <span class="block truncate text-xs text-stone-500">
                <template v-for="(r, i) in m.roles" :key="r"><span :class="r === m.preferred_role ? 'font-semibold text-rose-700' : ''">{{ r === m.preferred_role ? "★ " : "" }}{{ r }}</span>{{ i < m.roles.length - 1 ? " · " : "" }}</template>
              </span>
              <span class="mt-0.5 flex flex-wrap items-center gap-x-2 text-[11px] text-stone-500">
                <span
                  class="inline-flex items-center gap-1 font-semibold"
                  :class="m.has_account ? 'text-emerald-700' : 'text-sky-700'"
                  :title="m.has_account ? `Signs in as ${m.user}` : 'No account yet — invite them from their card'"
                >
                  <span class="h-1.5 w-1.5 rounded-full" :class="m.has_account ? 'bg-emerald-500' : 'bg-sky-400'" />
                  {{ m.has_account ? "Has login" : "No account yet" }}
                </span>
                <span>Since {{ tenure(m.since).since }} · {{ m.served_total }} served</span>
              </span>
            </span>
          </span>
          <span class="hidden items-center gap-2 lg:flex">
            <span class="w-10 text-sm font-bold text-stone-900">{{ m.reliability }}%</span>
            <span class="h-1.5 flex-1 overflow-hidden rounded-full bg-stone-100"><span class="block h-full rounded-full" :class="relCls(m.reliability)" :style="{ width: m.reliability + '%' }" /></span>
          </span>
          <span class="hidden text-center text-sm lg:block" :class="m.rejects >= 2 ? 'font-bold text-rose-700' : 'text-stone-600'">{{ m.rejects }}</span>
          <span class="hidden text-center text-sm lg:block" :class="m.late ? 'font-bold text-amber-700' : 'text-stone-600'">{{ m.late }}</span>
          <span class="hidden text-center text-sm lg:block" :class="m.no_show + m.neglected ? 'font-bold text-rose-700' : 'text-stone-600'">{{ m.no_show + m.neglected }}</span>
          <span class="hidden text-center text-sm lg:block" :class="m.filled_in ? 'font-bold text-violet-700' : 'text-stone-600'">{{ m.filled_in }}</span>
          <span class="hidden lg:block"><HeatStrip :history="m.history" size="sm" /></span>
          <!-- mobile summary -->
          <span class="text-right lg:hidden">
            <span class="block text-sm font-bold" :class="m.reliability >= 90 ? 'text-emerald-700' : m.reliability >= 75 ? 'text-amber-700' : 'text-rose-700'">{{ m.reliability }}%</span>
            <span class="block text-[11px] text-stone-500">{{ m.rejects }}↩ {{ m.late }}⏱ {{ m.no_show + m.neglected }}✕</span>
          </span>
        </button>
        <div v-if="shown.length" class="hidden items-center justify-end gap-3 border-t border-stone-100 bg-stone-50/80 px-5 py-2.5 lg:flex">
          <span class="text-[11px] font-semibold text-stone-500">Last 12</span><HeatLegend />
        </div>
        <div v-if="!shown.length" class="p-10 text-center text-sm text-stone-500">
          <template v-if="!members.length">No one on the music team yet. <button v-if="session.isLeader" class="font-semibold text-rose-700 hover:underline" @click="adding = true">Add the first member</button></template>
          <template v-else>Nobody matches this filter.</template>
        </div>
      </section>
    </div>

    <AddMemberSheet v-if="adding" :roles="roles" @close="adding = false" @done="load" />
    <MemberSheet v-if="opened" :key="opened.name" :m="opened" :roles="roles" @close="openName = null" @changed="load" />
  </div>
</template>
