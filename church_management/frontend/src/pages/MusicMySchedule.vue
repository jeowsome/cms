<script setup>
/** Member workspace: my upcoming slots with accept / swap / decline, songs and lineup. */
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { useSessionStore } from "@/stores/session";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate, fmtTime, relDays, tenure, fmtPractice } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import InfoTip from "@/components/music/InfoTip.vue";
import MemberServiceCard from "@/components/music/MemberServiceCard.vue";
import DeclineSheet from "@/components/music/DeclineSheet.vue";
import SwapSheet from "@/components/music/SwapSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";
import SundaySheet from "@/components/music/SundaySheet.vue";

const API = "church_management.api.music_schedule.";
const session = useSessionStore();
const data = ref(null);
const loading = ref(true);
const busy = reactive({});
const declining = ref(null);
const swapping = ref(null);
const received = ref([]);
const managing = ref(null); // { date, tab }
const sent = ref([]);

const member = computed(() => data.value?.member);
const stats = computed(() => data.value?.stats || {});
const services = computed(() => data.value?.services || []);
const ledRecent = computed(() => data.value?.led_recent || []);
const waiting = computed(() => services.value.filter((s) => s.status === "assigned"));
const next = computed(() => services.value[0] || null);
const since = computed(() => tenure(member.value?.since));
const firstName = computed(() => (member.value?.full_name || "").split(" ")[0]);

async function load() {
  if (!session.ready) await session.refresh();
  try {
    data.value = await call(API + "get_my_dashboard");
    // A card waits for an answer while its main slot or any extra duty does.
    for (const s of data.value?.services || []) {
      if ((s.extras || []).some((x) => x.status === "assigned")) s.status = "assigned";
    }
    if (data.value?.member) {
      const [r, s] = await Promise.all([
        call("church_management.api.music_team.list_swap_requests", { direction: "received", status: "pending" }),
        call("church_management.api.music_team.list_swap_requests", { direction: "sent", status: "pending" }),
      ]);
      received.value = r || [];
      sent.value = s || [];
    }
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
  timer = setTimeout(load, 400);
});

// A card's rows: the main slot plus any extra duty (Devotion, Laptop) that day.
const rowsOf = (s) => [s.row_name, ...(s.extras || []).map((x) => x.row_name)];

async function accept(s, quiet = false) {
  busy[s.row_name] = true;
  try {
    await call(API + "confirm_slots", { row_names: JSON.stringify(rowsOf(s)) });
    s.status = "accepted";
    (s.extras || []).forEach((x) => (x.status = "accepted"));
    if (!quiet) {
      toast({
        title: "See you there!",
        body: `${s.role} · ${fmtDate(s.date)} ${s.service}`,
        action: { label: "Undo", run: () => undo(s) },
      });
    }
  } catch (e) {
    toastError(e);
  } finally {
    busy[s.row_name] = false;
  }
}

async function undo(s) {
  busy[s.row_name] = true;
  try {
    for (const row_name of rowsOf(s)) await call(API + "unconfirm_assignment", { row_name });
    s.status = "assigned";
    (s.extras || []).forEach((x) => (x.status = "assigned"));
    toast({ title: "Marked as waiting again", tone: "info" });
  } catch (e) {
    toastError(e);
  } finally {
    busy[s.row_name] = false;
  }
}

async function acceptAll() {
  const list = [...waiting.value];
  try {
    // One call: the leaders get one alert per Sunday, not one per slot.
    await call(API + "confirm_slots", { row_names: JSON.stringify(list.flatMap(rowsOf)) });
    for (const s of list) {
      s.status = "accepted";
      (s.extras || []).forEach((x) => (x.status = "accepted"));
    }
    toast({ title: `Accepted ${list.length} slot${list.length > 1 ? "s" : ""}`, body: "Thank you for serving!" });
  } catch (e) {
    toastError(e);
  }
}

async function respondSwap(r, response) {
  try {
    await call("church_management.api.music_team.respond_swap", { name: r.name, response });
    toast(response === "accept" ? { title: "Swap accepted", body: "The slot is yours now." } : { title: "Swap declined", tone: "info" });
    load();
  } catch (e) {
    toastError(e);
  }
}

async function cancelSwap(r) {
  try {
    await call("church_management.api.music_team.cancel_swap", { name: r.name });
    toast({ title: "Swap request cancelled", tone: "info" });
    load();
  } catch (e) {
    toastError(e);
  }
}

const restTone = computed(() => (stats.value.needs_rest ? "amber" : "emerald"));
</script>

<template>
  <div class="min-h-full bg-[#f5f2ed]">
    <MusicHeader title="My schedule" :subtitle="member ? `${services.length} upcoming slot${services.length === 1 ? '' : 's'}` : ''" />

    <!-- Loading -->
    <div v-if="loading" class="mx-auto max-w-5xl space-y-4 p-4 md:p-6">
      <Skeleton class="h-40 rounded-3xl" />
      <div class="grid grid-cols-2 gap-3 md:grid-cols-4"><Skeleton v-for="i in 4" :key="i" class="h-24 rounded-2xl" /></div>
      <Skeleton v-for="i in 2" :key="'c' + i" class="h-56 rounded-3xl" />
    </div>

    <!-- Not linked -->
    <div v-else-if="!member" class="mx-auto max-w-lg p-6">
      <div class="rounded-3xl bg-white p-8 text-center shadow-sm ring-1 ring-stone-200">
        <p class="font-display text-lg font-bold text-stone-900">Your account isn't linked yet</p>
        <p class="mt-2 text-sm text-stone-600">
          Ask a music team leader to link your login to your music team record. Once linked, your slots, songs and lineup show up here.
        </p>
      </div>
    </div>

    <div v-else class="mx-auto max-w-5xl space-y-5 p-4 md:p-6">
      <!-- Hero -->
      <section class="relative overflow-hidden rounded-3xl bg-gradient-to-br from-rose-700 via-rose-800 to-[#3b0716] p-5 text-white shadow-lg shadow-rose-900/20 md:p-7">
        <div class="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-white/10" />
        <div class="pointer-events-none absolute -bottom-20 right-24 h-40 w-40 rounded-full bg-white/5" />
        <div class="relative flex flex-col gap-5 md:flex-row md:items-end md:justify-between">
          <div class="min-w-0">
            <p class="text-sm font-medium text-rose-100">Hi {{ firstName }},</p>
            <template v-if="next">
              <p class="mt-3 text-[11px] font-bold uppercase tracking-[0.16em] text-rose-200">Next up · {{ relDays(next.date) }}</p>
              <p class="mt-1 font-display text-[26px] font-extrabold leading-tight sm:text-3xl md:text-4xl">{{ fmtDate(next.date, { weekday: "long", month: "long", day: "numeric" }) }}</p>
              <p class="mt-1 text-rose-100">{{ next.service }} worship · {{ fmtTime(next.time) }} · <span class="font-bold text-white">{{ next.role }}</span></p>
              <p v-if="next.practice_datetime" class="mt-1 text-sm text-rose-200">Practice {{ fmtPractice(next.practice_datetime) }}<template v-if="next.practice_location"> · {{ next.practice_location }}</template></p>
            </template>
            <template v-else>
              <p class="mt-3 font-display text-2xl font-bold">No upcoming slots</p>
              <p class="mt-1 text-sm text-rose-100">Enjoy the rest — keep your availability up to date so the next rotation fits you.</p>
            </template>
          </div>
          <div v-if="waiting.length" class="shrink-0 rounded-2xl bg-white/10 p-4 ring-1 ring-white/20 backdrop-blur">
            <p class="text-sm font-semibold">{{ waiting.length }} slot{{ waiting.length > 1 ? "s" : "" }} waiting for your answer</p>
            <button class="mt-2 w-full rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-rose-800 hover:bg-rose-50" @click="acceptAll">Accept all</button>
          </div>
        </div>
      </section>

      <!-- Stats -->
      <section class="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <div class="rounded-2xl bg-white p-4 ring-1 ring-stone-200/80">
          <p class="text-xs font-semibold text-stone-500">Serving since</p>
          <p class="mt-1 font-display text-xl font-bold text-stone-900">{{ since.since }}</p>
          <p class="text-xs text-stone-500">{{ since.length }} · {{ stats.served_total || 0 }} services</p>
        </div>
        <div class="rounded-2xl bg-white p-4 ring-1 ring-stone-200/80">
          <p class="text-xs font-semibold text-stone-500">Upcoming slots</p>
          <p class="mt-1 font-display text-xl font-bold text-stone-900">{{ services.length }}</p>
          <p class="text-xs" :class="waiting.length ? 'font-semibold text-amber-700' : 'text-stone-500'">{{ waiting.length ? `${waiting.length} waiting` : "All accepted" }}</p>
        </div>
        <div class="rounded-2xl bg-white p-4 ring-1 ring-stone-200/80">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-stone-500">Reliability</p>
            <InfoTip title="How reliability works" align="right">
              <p>Everyone starts at 100. Over the last 12 months:</p>
              <p>−4 for each declined slot · −5 for arriving late · −15 for a missed service · +2 for each fill-in (up to +10).</p>
              <p>Declining early is always better than not showing up.</p>
            </InfoTip>
          </div>
          <p class="mt-1 font-display text-xl font-bold" :class="stats.reliability >= 90 ? 'text-emerald-700' : stats.reliability >= 75 ? 'text-amber-700' : 'text-rose-700'">{{ stats.reliability ?? "—" }}%</p>
          <div class="mt-1.5 h-1.5 overflow-hidden rounded-full bg-stone-100"><div class="h-full rounded-full bg-emerald-500" :style="{ width: (stats.reliability || 0) + '%' }" /></div>
        </div>
        <div class="rounded-2xl p-4 ring-1" :class="restTone === 'amber' ? 'bg-amber-50 ring-amber-200' : 'bg-white ring-stone-200/80'">
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold text-stone-500">Rest status</p>
            <InfoTip title="Needs rest" align="right">
              <p>You're flagged when you serve {{ data.threshold }} services in a row, or 5 of your last 6.</p>
              <p>Auto-assign picks rested teammates first, so flagged members get a break.</p>
            </InfoTip>
          </div>
          <p class="mt-1 flex items-center gap-2 font-display text-xl font-bold" :class="restTone === 'amber' ? 'text-amber-800' : 'text-emerald-700'">
            <span class="h-2.5 w-2.5 rounded-full" :class="restTone === 'amber' ? 'animate-pulse bg-amber-500' : 'bg-emerald-500'" />
            {{ stats.needs_rest ? "Needs rest" : "Fresh" }}
          </p>
          <RouterLink to="/music/rhythm" class="text-xs font-semibold text-stone-500 hover:text-rose-700">{{ stats.streak || 0 }} in a row · see rhythm →</RouterLink>
        </div>
      </section>

      <!-- Swap requests -->
      <section v-if="received.length || sent.length" class="space-y-2">
        <div v-for="r in received" :key="r.name" class="flex flex-col gap-3 rounded-2xl bg-sky-50 p-4 ring-1 ring-sky-200 sm:flex-row sm:items-center">
          <MusicAvatar :id="r.from_member" :name="r.from_member_name" :size="40" />
          <div class="min-w-0 flex-1">
            <p class="text-sm font-semibold text-stone-900">{{ r.from_member_name }} asks you to take their slot</p>
            <p class="text-[13px] text-stone-600">{{ r.music_role }} · {{ fmtDate(r.sunday_date) }} {{ r.service_time }}<template v-if="r.reason"> · “{{ r.reason }}”</template></p>
          </div>
          <div class="flex gap-2">
            <button class="rounded-xl bg-sky-700 px-4 py-2 text-sm font-bold text-white hover:bg-sky-800" @click="respondSwap(r, 'accept')">Take it</button>
            <button class="rounded-xl bg-white px-4 py-2 text-sm font-semibold text-stone-700 ring-1 ring-stone-200 hover:bg-stone-50" @click="respondSwap(r, 'reject')">Can't</button>
          </div>
        </div>
        <div v-for="r in sent" :key="r.name" class="flex items-center gap-3 rounded-2xl bg-white p-3 ring-1 ring-stone-200">
          <span class="rounded-lg bg-stone-100 px-2 py-1 text-[11px] font-bold text-stone-600">Pending</span>
          <p class="min-w-0 flex-1 truncate text-sm text-stone-700">Asked <b>{{ r.to_member_name }}</b> to take {{ r.music_role }} · {{ fmtDate(r.sunday_date) }} {{ r.service_time }}</p>
          <button class="text-sm font-semibold text-rose-700 hover:underline" @click="cancelSwap(r)">Cancel</button>
        </div>
      </section>

      <!-- Services -->
      <section class="space-y-4">
        <MemberServiceCard
          v-for="(s, i) in services"
          :key="s.row_name"
          :svc="s"
          :featured="i === 0"
          :busy="!!busy[s.row_name]"
          @accept="accept(s)"
          @undo="undo(s)"
          @decline="declining = s"
          @swap="swapping = s"
          @manage="(tab) => (managing = { date: s.date, tab })"
          @decline-extra="(x) => (declining = { row_name: x.row_name, date: s.date, service: s.service, time: s.time, role: x.role, extra: true })"
        />
        <div v-if="!services.length" class="rounded-3xl border-2 border-dashed border-stone-300 p-10 text-center">
          <p class="font-semibold text-stone-700">Nothing scheduled yet</p>
          <p class="mt-1 text-sm text-stone-500">When the leaders release the next rotation, your slots appear here and you'll get a notification.</p>
        </div>
      </section>

      <!-- Services this member led: mark who was late or absent -->
      <section v-if="ledRecent.length" class="space-y-3">
        <div>
          <h2 class="font-display text-lg font-bold text-stone-900">Services you led</h2>
          <p class="text-sm text-stone-500">Mark anyone who came late or was absent. It feeds the team's reliability scores.</p>
        </div>
        <MemberServiceCard
          v-for="s in ledRecent"
          :key="'led' + s.row_name"
          :svc="s"
          @manage="(tab) => (managing = { date: s.date, tab })"
        />
      </section>
    </div>

    <SundaySheet v-if="managing" :date="managing.date" :tab="managing.tab" @close="managing = null; load()" />
    <DeclineSheet v-if="declining" :item="declining" @close="declining = null" @done="load" @swap="swapping = declining" />
    <SwapSheet v-if="swapping && member" :item="swapping" :member="member.name" @close="swapping = null" @done="load" />
  </div>
</template>
