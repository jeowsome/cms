<script setup>
/** Leader: service templates (roles per service, practice), rotation rules and next month's release. */
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate, fmtTime, daysUntil } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import InfoTip from "@/components/music/InfoTip.vue";
import SlotLights from "@/components/music/SlotLights.vue";

const API = "church_management.api.music_schedule.";
const router = useRouter();
const s = ref(null);
const loading = ref(true);
const saving = ref(false);
const busy = ref("");
const dirty = ref(false);
const lineup = ref([]); // next month: [{ evening, slots: [filled?] }]

async function load() {
  try {
    s.value = await call(API + "get_rotation_settings");
    dirty.value = false;
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
  loadLineup();
}
onMounted(load);
// Counted like the Lineups page: the slots each service needs, plus any extra duty someone has.
async function loadLineup() {
  const m = s.value?.next_month;
  if (!m) return;
  try {
    const b = await call(API + "get_board", { month: m.month, year: m.year });
    // A Sunday another department leads isn't ours to fill.
    lineup.value = b.services.filter((v) => !v.led_by).map((v) => ({
      evening: v.service === "Evening",
      slots: v.slots.filter((x) => x.required || x.member).map((x) => x.status !== "open"),
    }));
  } catch {
    lineup.value = []; // the page works without it
  }
}

function touch() {
  dirty.value = true;
}
function toggleRole(svc, role) {
  const list = s.value.roles[svc];
  const on = !list.includes(role);
  s.value.roles[svc] = s.value.all_roles.filter((r) => (r === role ? on : list.includes(r)));
  if (on && !s.value.counts[svc][role]) s.value.counts[svc][role] = role === "Back Up Singer" ? 2 : 1;
  touch();
}
function setCount(svc, role, delta) {
  const c = s.value.counts[svc];
  c[role] = Math.max(1, Math.min(4, (c[role] || 1) + delta));
  touch();
}
// Sundays another department leads, such as every 2nd Sunday.
const WEEKS = ["1st", "2nd", "3rd", "4th", "5th"];
const departmentOf = (w) => s.value.department_sundays?.find((r) => r.week === w)?.department || "";
function setDepartment(w, name) {
  s.value.department_sundays = [...(s.value.department_sundays || []).filter((r) => r.week !== w), ...(name.trim() ? [{ week: w, department: name }] : [])];
  touch();
}
// Every service needs these, so they can't be switched off. They go to people
// already in the lineup, so they add nobody.
const EXTRA = ["Devotion", "Laptop"];
const slotTotal = (svc) => s.value.roles[svc].filter((r) => !EXTRA.includes(r)).reduce((n, r) => n + (s.value.counts[svc][r] || 1), 0);

async function save() {
  saving.value = true;
  try {
    const v = s.value;
    s.value = await call(API + "save_rotation_settings", {
      patch: JSON.stringify({
        release_timing: v.release_timing,
        auto_draft: v.auto_draft,
        sunday_lineup_policy: v.sunday_lineup_policy,
        max_consecutive_before_rest: v.max_consecutive_before_rest,
        auto_fill_on_decline: v.auto_fill_on_decline,
        roles: v.roles,
        counts: v.counts,
        practice_weekday: v.practice_weekday,
        practice_time: v.practice_time,
        practice_location: v.practice_location,
        ...(v.department_sundays ? { department_sundays: JSON.stringify(v.department_sundays) } : {}),
      }),
    });
    dirty.value = false;
    toast({ title: "Rotation settings saved" });
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}

async function generate(publish) {
  busy.value = publish ? "publish" : "draft";
  try {
    if (dirty.value) await save();
    const nm = s.value.next_month;
    const args = { month: nm.month, year: nm.year, publish: publish ? 1 : 0 };
    let r = await call(API + "generate_month", args);
    if (r.open_duties?.length) {
      const filled = r.filled;
      if (!confirm(`Still nobody on:\n\n${r.open_duties.join("\n")}\n\nPublish anyway?`)) return await load();
      r = await call(API + "generate_month", { ...args, allow_open: 1 });
      r.filled += filled;
    }
    toast(publish
      ? { title: `${nm.month} rotation published`, body: `Filled ${r.filled} slots · ${r.notified || 0} members notified.` }
      : { title: `${nm.month} drafted`, body: `Auto-assign filled ${r.filled} slots. Review it before publishing.`, action: { label: "Review", run: () => router.push("/music/lineup") } });
    await load();
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = "";
  }
}

const TIMINGS = [
  { id: "End of Month", hint: "Last day of the month before" },
  { id: "25th of Month", hint: "About a week early" },
  { id: "2 Weeks Prior", hint: "Two weeks before the first Sunday" },
];
const nm = computed(() => s.value?.next_month || {});
const releaseIn = computed(() => daysUntil(s.value?.release_date));
const practiceTimeInput = computed({
  get: () => (s.value?.practice_time || "16:00:00").slice(0, 5),
  set: (v) => { s.value.practice_time = v + ":00"; touch(); },
});
</script>

<template>
  <div class="min-h-full bg-[#f5f2ed]">
    <MusicHeader title="Rotation & templates" subtitle="How lineups are built and released" />

    <div v-if="loading" class="mx-auto max-w-6xl space-y-4 p-4 md:p-6"><Skeleton class="h-40 rounded-3xl" /><Skeleton class="h-96 rounded-3xl" /></div>

    <div v-else-if="s" class="mx-auto max-w-6xl space-y-5 p-4 pb-28 md:p-6 md:pb-28">
      <!-- Next month -->
      <section class="relative overflow-hidden rounded-3xl bg-gradient-to-br from-stone-900 via-stone-800 to-rose-950 p-5 text-white shadow-lg md:p-7">
        <div class="pointer-events-none absolute -right-10 -top-10 h-48 w-48 rounded-full bg-rose-500/20 blur-2xl" />
        <div class="relative flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
          <div>
            <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-rose-200">Next rotation</p>
            <p class="mt-1 font-display text-3xl font-extrabold">{{ nm.month }} {{ nm.year }}</p>
            <p class="mt-1 text-sm text-stone-300">
              <template v-if="nm.status === 'Published'">Published · {{ nm.assigned }} slots assigned.</template>
              <template v-else-if="nm.assigned">Drafted · {{ nm.assigned }} slots assigned, not yet published.</template>
              <template v-else>Not drafted yet.</template>
              Release day {{ fmtDate(s.release_date) }}<template v-if="releaseIn > 0"> (in {{ releaseIn }} day{{ releaseIn > 1 ? "s" : "" }})</template>.
            </p>
            <p v-if="s.auto_draft" class="mt-1 text-xs text-stone-400">On release day the app drafts it automatically and alerts the leaders to review.</p>
          </div>
          <div class="flex flex-wrap gap-2">
            <button
              class="inline-flex items-center gap-2 rounded-xl bg-white/10 px-4 py-2.5 text-sm font-bold ring-1 ring-white/25 hover:bg-white/20 disabled:opacity-50"
              :disabled="!!busy"
              @click="generate(false)"
            >
              <span v-if="busy === 'draft'" class="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
              {{ nm.assigned ? "Fill remaining slots" : "Draft with auto-assign" }}
            </button>
            <button
              v-if="nm.status !== 'Published'"
              class="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-bold text-rose-800 shadow hover:bg-rose-50 disabled:opacity-50"
              :disabled="!!busy"
              @click="generate(true)"
            >
              <span v-if="busy === 'publish'" class="h-4 w-4 animate-spin rounded-full border-2 border-rose-200 border-t-rose-700" />
              Publish & notify team
            </button>
            <RouterLink to="/music/lineup" class="rounded-xl px-3 py-2.5 text-sm font-semibold text-stone-300 hover:text-white">Open lineups →</RouterLink>
          </div>
        </div>
        <SlotLights v-if="lineup.length" class="relative mt-4" :services="lineup" />
      </section>

      <div class="grid gap-5 lg:grid-cols-5">
        <!-- Templates -->
        <section class="space-y-4 lg:col-span-3">
          <div v-for="svc in ['Morning', 'Evening']" :key="svc" class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80">
            <div class="flex items-start justify-between gap-3">
              <div>
                <p class="text-[11px] font-bold uppercase tracking-[0.14em]" :class="svc === 'Morning' ? 'text-rose-700' : 'text-stone-600'">Every Sunday · {{ fmtTime(s.service_times[svc]) }}</p>
                <h2 class="font-display text-lg font-bold text-stone-900">{{ svc }} worship</h2>
              </div>
              <span class="rounded-full bg-stone-100 px-2.5 py-1 text-xs font-bold text-stone-600">{{ slotTotal(svc) }} people</span>
            </div>
            <p class="mt-1 text-sm text-stone-500">Roles every {{ svc.toLowerCase() }} lineup needs, and how many of each. Auto-assign fills these.</p>
            <div class="mt-3 flex flex-wrap gap-2">
              <button
                v-for="r in s.all_roles" :key="r"
                class="rounded-full px-3.5 py-2 text-sm font-semibold ring-1 transition"
                :class="s.roles[svc].includes(r) ? 'bg-rose-700 text-white ring-rose-700 shadow-sm' : 'bg-white text-stone-500 ring-stone-200 hover:ring-stone-300 hover:text-stone-800'"
                :aria-pressed="s.roles[svc].includes(r)"
                :disabled="EXTRA.includes(r) && s.roles[svc].includes(r)"
                :title="EXTRA.includes(r) ? 'Every service needs this' : undefined"
                @click="toggleRole(svc, r)"
              >{{ r }}</button>
            </div>
            <div class="mt-4 divide-y divide-stone-100 rounded-2xl bg-stone-50/80 ring-1 ring-stone-100">
              <div v-for="r in s.roles[svc]" :key="r" class="flex items-center justify-between gap-3 px-3 py-2">
                <span class="min-w-0">
                  <span class="block text-sm font-semibold text-stone-800">{{ r }}</span>
                  <span v-if="r === 'Devotion'" class="block text-[11px] text-stone-500">Required · goes to someone already in the lineup</span>
                  <span v-else-if="r === 'Laptop'" class="block text-[11px] text-stone-500">Required · goes to a backup singer in the lineup</span>
                </span>
                <div class="flex items-center rounded-xl bg-white p-0.5 ring-1 ring-stone-200">
                  <button class="h-7 w-7 rounded-lg font-bold text-stone-600 hover:bg-stone-100 disabled:opacity-30" :disabled="(s.counts[svc][r] || 1) <= 1" :aria-label="`Fewer ${r}`" @click="setCount(svc, r, -1)">−</button>
                  <span class="w-7 text-center text-sm font-bold text-stone-900">{{ s.counts[svc][r] || 1 }}</span>
                  <button class="h-7 w-7 rounded-lg font-bold text-stone-600 hover:bg-stone-100 disabled:opacity-30" :disabled="(s.counts[svc][r] || 1) >= 4" :aria-label="`More ${r}`" @click="setCount(svc, r, 1)">+</button>
                </div>
              </div>
            </div>
          </div>

          <div class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80">
            <h2 class="font-display text-lg font-bold text-stone-900">Practice</h2>
            <p class="mt-1 text-sm text-stone-500">Default for new months; the worship leader can change any week in Lineups.</p>
            <div class="mt-3 grid gap-3 sm:grid-cols-3">
              <label class="block">
                <span class="mb-1 block text-xs font-semibold text-stone-600">Day</span>
                <select v-model="s.practice_weekday" class="cm-field cm-select" @change="touch">
                  <option v-for="d in ['Saturday', 'Friday', 'Thursday', 'Wednesday', 'Sunday']" :key="d">{{ d }}</option>
                </select>
              </label>
              <label class="block">
                <span class="mb-1 block text-xs font-semibold text-stone-600">Time</span>
                <input v-model="practiceTimeInput" type="time" class="cm-field" />
              </label>
              <label class="block">
                <span class="mb-1 block text-xs font-semibold text-stone-600">Where</span>
                <input v-model="s.practice_location" class="cm-field" placeholder="Church" @input="touch" />
              </label>
            </div>
          </div>
        </section>

        <!-- Rules -->
        <section class="space-y-4 lg:col-span-2">
          <div class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80">
            <h2 class="font-display text-lg font-bold text-stone-900">Release next month</h2>
            <div class="mt-3 space-y-2">
              <label
                v-for="t in TIMINGS" :key="t.id"
                class="flex cursor-pointer items-center gap-3 rounded-2xl p-3 ring-1 transition"
                :class="s.release_timing === t.id ? 'bg-rose-50 ring-rose-300' : 'ring-stone-200 hover:ring-stone-300'"
              >
                <input v-model="s.release_timing" type="radio" :value="t.id" class="h-4 w-4 accent-rose-700" @change="touch" />
                <span><span class="block text-sm font-semibold text-stone-900">{{ t.id }}</span><span class="block text-xs text-stone-500">{{ t.hint }}</span></span>
              </label>
            </div>
            <label class="mt-3 flex items-center justify-between gap-3 rounded-2xl bg-stone-50 p-3">
              <span><span class="block text-sm font-semibold text-stone-900">Draft automatically</span><span class="block text-xs text-stone-500">Leaders review and publish</span></span>
              <input v-model="s.auto_draft" type="checkbox" :true-value="1" :false-value="0" class="h-5 w-5 accent-rose-700" @change="touch" />
            </label>
          </div>

          <div class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80">
            <h2 class="font-display text-lg font-bold text-stone-900">Sunday lineups</h2>
            <div class="mt-3 grid grid-cols-1 gap-2">
              <label
                v-for="p in ['Separate lineups', 'Same lineup for both services']" :key="p"
                class="flex cursor-pointer items-center gap-3 rounded-2xl p-3 ring-1 transition"
                :class="s.sunday_lineup_policy === p ? 'bg-rose-50 ring-rose-300' : 'ring-stone-200 hover:ring-stone-300'"
              >
                <input v-model="s.sunday_lineup_policy" type="radio" :value="p" class="h-4 w-4 accent-rose-700" @change="touch" />
                <span>
                  <span class="block text-sm font-semibold text-stone-900">{{ p }}</span>
                  <span class="block text-xs text-stone-500">{{ p === "Separate lineups" ? "Morning and evening get different people where possible" : "Evening copies the morning team" }}</span>
                </span>
              </label>
            </div>
          </div>

          <div v-if="s.department_sundays" class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80">
            <h2 class="font-display text-lg font-bold text-stone-900">Sundays led by a department</h2>
            <p class="mt-1 text-sm text-stone-500">Auto-assign skips these every month, and their slots aren't counted as open. Leave blank for the music team.</p>
            <div class="mt-3 space-y-2">
              <label v-for="(w, i) in WEEKS" :key="w" class="flex items-center gap-3">
                <span class="w-24 shrink-0 text-sm font-semibold text-stone-700">{{ w }} Sunday</span>
                <input :value="departmentOf(i + 1)" class="cm-field min-w-0 flex-1" maxlength="60" placeholder="Music Team" @input="setDepartment(i + 1, $event.target.value)" />
              </label>
            </div>
          </div>

          <div class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80">
            <div class="flex items-center gap-2">
              <h2 class="font-display text-lg font-bold text-stone-900">Rest & fill-ins</h2>
              <InfoTip title="How auto-assign chooses" align="right">
                <p>For each open slot it looks at members who play the role and are free that day, then ranks them:</p>
                <p>1. Not flagged “needs rest” · 2. Shortest current streak · 3. Fewest slots this month · 4. Preferred role · 5. Highest reliability.</p>
              </InfoTip>
            </div>
            <div class="mt-3 flex items-center justify-between gap-3">
              <span><span class="block text-sm font-semibold text-stone-900">Rest after</span><span class="block text-xs text-stone-500">services in a row (or 5 of the last 6)</span></span>
              <div class="flex items-center rounded-xl bg-stone-100 p-1">
                <button class="h-8 w-8 rounded-lg text-lg font-bold text-stone-600 hover:bg-white" aria-label="Fewer" @click="s.max_consecutive_before_rest = Math.max(2, s.max_consecutive_before_rest - 1); touch()">−</button>
                <span class="w-8 text-center font-display text-lg font-bold">{{ s.max_consecutive_before_rest }}</span>
                <button class="h-8 w-8 rounded-lg text-lg font-bold text-stone-600 hover:bg-white" aria-label="More" @click="s.max_consecutive_before_rest = Math.min(12, s.max_consecutive_before_rest + 1); touch()">+</button>
              </div>
            </div>
            <label class="mt-3 flex items-center justify-between gap-3 rounded-2xl bg-stone-50 p-3">
              <span><span class="block text-sm font-semibold text-stone-900">Auto-fill when someone declines</span><span class="block text-xs text-stone-500">The best free member with the same role takes the slot</span></span>
              <input v-model="s.auto_fill_on_decline" type="checkbox" :true-value="1" :false-value="0" class="h-5 w-5 accent-rose-700" @change="touch" />
            </label>
          </div>
        </section>
      </div>
    </div>

    <!-- Save bar -->
    <Transition name="mt-bar">
      <div v-if="dirty" class="fixed inset-x-0 bottom-16 z-40 flex justify-center px-4 md:bottom-6">
        <div class="flex w-full max-w-md items-center gap-3 rounded-2xl bg-stone-900 p-2 pl-4 text-white shadow-2xl">
          <span class="flex-1 text-sm font-semibold">Unsaved changes</span>
          <button class="rounded-xl px-3 py-2 text-sm font-semibold text-stone-300 hover:text-white" @click="load">Discard</button>
          <button class="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-sm font-bold hover:bg-rose-500" :disabled="saving" @click="save">
            <span v-if="saving" class="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />Save
          </button>
        </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.mt-bar-enter-active, .mt-bar-leave-active { transition: all 0.22s cubic-bezier(0.16, 1, 0.3, 1); }
.mt-bar-enter-from, .mt-bar-leave-to { opacity: 0; transform: translateY(16px); }
</style>
