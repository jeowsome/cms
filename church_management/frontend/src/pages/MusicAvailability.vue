<script setup>
/** Member: the roles I play (and my favourite) plus the dates I can't serve. */
import { computed, onMounted, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate, KIND_LABELS, daysUntil } from "@/utils/musicFormat";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import QuickAvailability from "@/components/music/QuickAvailability.vue";

const API = "church_management.api.music_schedule.";
const data = ref(null);
const loading = ref(true);
const roles = ref([]);
const preferred = ref(null);
const saving = ref(false);
const adding = ref(false);
const dirty = ref(false);

const allRoles = computed(() => data.value?.all_roles || []);
const away = computed(() => data.value?.unavailability || []);

async function load() {
  try {
    data.value = await call(API + "get_my_dashboard");
    if (!dirty.value) {
      roles.value = [...(data.value?.member?.roles || [])];
      preferred.value = data.value?.member?.preferred_role || null;
    }
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(load);
useRealtime("music_team_event", (m) => {
  if (["unavailability_added", "unavailability_removed", "roles_updated"].includes(m.action)) load();
});

function toggle(r) {
  dirty.value = true;
  const i = roles.value.indexOf(r);
  if (i >= 0) {
    roles.value.splice(i, 1);
    if (preferred.value === r) preferred.value = null;
  } else roles.value.push(r);
}
function star(r) {
  dirty.value = true;
  if (!roles.value.includes(r)) roles.value.push(r);
  preferred.value = preferred.value === r ? null : r;
}

async function saveRoles() {
  saving.value = true;
  try {
    await call(API + "set_my_roles", { roles: JSON.stringify(roles.value), preferred: preferred.value || "" });
    dirty.value = false;
    toast({ title: "Roles saved", body: "Auto-assign uses these from the next rotation." });
  } catch (e) {
    toastError(e);
  } finally {
    saving.value = false;
  }
}

async function remove(u) {
  try {
    await call("church_management.api.music_team.delete_unavailability", { name: u.name });
    toast({ title: "Removed", body: "You can be scheduled on those dates again.", tone: "info" });
    load();
  } catch (e) {
    toastError(e);
  }
}

function rangeLabel(u) {
  return u.from_date === u.to_date ? fmtDate(u.from_date) : `${fmtDate(u.from_date)} – ${fmtDate(u.to_date)}`;
}
</script>

<template>
  <div class="min-h-full bg-[#f5f2ed]">
    <MusicHeader title="Skills & availability" subtitle="What you play and when you're free" />

    <div v-if="loading" class="mx-auto grid max-w-5xl gap-4 p-4 md:grid-cols-2 md:p-6">
      <Skeleton class="h-72 rounded-3xl" /><Skeleton class="h-72 rounded-3xl" />
    </div>

    <div v-else-if="!data?.member" class="mx-auto max-w-lg p-6 text-center text-sm text-stone-600">Your account isn't linked to a music team record yet.</div>

    <div v-else class="mx-auto grid max-w-5xl gap-5 p-4 md:grid-cols-2 md:p-6">
      <!-- Roles -->
      <section class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80 md:p-6">
        <h2 class="font-display text-lg font-bold text-stone-900">Roles you play</h2>
        <p class="mt-1 text-sm text-stone-500">Tap to add or remove. Star the one you'd most like to play — auto-assign tries it first.</p>
        <div class="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
          <div
            v-for="r in allRoles" :key="r"
            class="flex items-center gap-2 rounded-2xl p-1 pl-3 ring-1 transition"
            :class="roles.includes(r) ? 'bg-rose-50 ring-rose-300' : 'bg-white ring-stone-200 hover:ring-stone-300'"
          >
            <button class="flex flex-1 items-center gap-2.5 py-2 text-left" :aria-pressed="roles.includes(r)" @click="toggle(r)">
              <span class="flex h-5 w-5 items-center justify-center rounded-md ring-2" :class="roles.includes(r) ? 'bg-rose-700 ring-rose-700' : 'ring-stone-300'">
                <svg v-if="roles.includes(r)" class="h-3 w-3 text-white" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
              </span>
              <span class="text-sm font-semibold" :class="roles.includes(r) ? 'text-rose-900' : 'text-stone-700'">{{ r }}</span>
            </button>
            <button
              class="flex h-9 w-9 items-center justify-center rounded-xl transition"
              :class="preferred === r ? 'text-amber-500' : 'text-stone-300 hover:text-amber-400'"
              :aria-label="`Make ${r} my preferred role`"
              :title="preferred === r ? 'Preferred role' : 'Make preferred'"
              @click="star(r)"
            >
              <svg class="h-5 w-5" :fill="preferred === r ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.48 3.499a.562.562 0 0 1 1.04 0l2.125 5.111a.563.563 0 0 0 .475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 0 0-.182.557l1.285 5.385a.562.562 0 0 1-.84.61l-4.725-2.885a.562.562 0 0 0-.586 0L6.982 20.54a.562.562 0 0 1-.84-.61l1.285-5.386a.562.562 0 0 0-.182-.557l-4.204-3.602a.562.562 0 0 1 .321-.988l5.518-.442a.563.563 0 0 0 .475-.345L11.48 3.5Z" /></svg>
            </button>
          </div>
        </div>
        <div class="mt-4 flex items-center justify-end gap-3">
          <span v-if="dirty" class="text-xs font-semibold text-amber-700">Unsaved changes</span>
          <button
            class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
            :disabled="!dirty || saving || !roles.length"
            @click="saveRoles"
          >
            <span v-if="saving" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
            Save roles
          </button>
        </div>
      </section>

      <!-- Availability -->
      <section class="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-stone-200/80 md:p-6">
        <div class="flex items-start justify-between gap-3">
          <div>
            <h2 class="font-display text-lg font-bold text-stone-900">Dates you can't serve</h2>
            <p class="mt-1 text-sm text-stone-500">Auto-assign and automatic fill-ins skip you on these dates.</p>
          </div>
          <button class="shrink-0 rounded-xl bg-stone-900 px-3.5 py-2 text-sm font-bold text-white hover:bg-stone-700" @click="adding = true">+ Add</button>
        </div>
        <ul class="mt-4 space-y-2">
          <li v-for="u in away" :key="u.name" class="flex items-center gap-3 rounded-2xl bg-stone-50 p-3 ring-1 ring-stone-100">
            <span class="flex h-10 w-10 shrink-0 flex-col items-center justify-center rounded-xl bg-white text-center ring-1 ring-stone-200">
              <span class="text-[9px] font-bold uppercase text-rose-700">{{ fmtDate(u.from_date, { month: "short" }) }}</span>
              <span class="font-display text-sm font-extrabold leading-none text-stone-900">{{ fmtDate(u.from_date, { day: "numeric" }) }}</span>
            </span>
            <span class="min-w-0 flex-1">
              <span class="block text-sm font-semibold text-stone-900">{{ rangeLabel(u) }}</span>
              <span class="block truncate text-xs text-stone-500">
                {{ KIND_LABELS[u.kind] || u.kind }}<template v-if="u.reason"> · {{ u.reason }}</template>
                <template v-if="daysUntil(u.from_date) <= 0"> · now</template>
              </span>
            </span>
            <button class="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50" @click="remove(u)">Remove</button>
          </li>
          <li v-if="!away.length" class="rounded-2xl border-2 border-dashed border-stone-200 p-6 text-center text-sm text-stone-500">
            You're available for every upcoming service.
          </li>
        </ul>
      </section>
    </div>

    <QuickAvailability v-if="adding && data?.member" :member="data.member.name" @close="adding = false" @saved="load" />
  </div>
</template>
