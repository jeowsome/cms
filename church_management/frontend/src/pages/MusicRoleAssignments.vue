<script setup>
/** Administrator: choose the Music Team Leaders and Worship Leaders from team members with a login. */
import { computed, onMounted, reactive, ref } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useRealtime } from "@/composables/useRealtime";
import { toast, toastError } from "@/composables/useMusicToasts";
import MusicHeader from "@/components/MusicHeader.vue";
import Skeleton from "@/components/music/Skeleton.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const API = "church_management.api.music_schedule.";
const members = ref([]);
const noLogin = ref([]);
const loading = ref(true);
const busy = reactive({});
const q = ref("");

async function load() {
  try {
    const r = await call(API + "get_music_role_board");
    members.value = r.members || [];
    noLogin.value = r.no_login || [];
  } catch (e) {
    toastError(e);
  } finally {
    loading.value = false;
  }
}
onMounted(load);
useRealtime("music_team_event", (m) => {
  if (m.action === "roles_updated") load();
});

const ROLES = [
  {
    id: "Music Team Leader", field: "is_music_leader",
    hint: "Runs the whole team: lineups, rotation, KPIs, sign-ups and announcements.",
  },
  {
    id: "Worship Leader", field: "is_worship_leader",
    hint: "Can be scheduled to lead worship. On the services they lead, they pick the songs, adjust the lineup and mark attendance.",
  },
];

const shown = computed(() => {
  const s = q.value.trim().toLowerCase();
  return members.value.filter((m) => !s || m.full_name.toLowerCase().includes(s) || (m.user || "").toLowerCase().includes(s));
});
const count = (field) => members.value.filter((m) => m[field]).length;

async function toggle(m, role) {
  const key = m.name + role.id;
  const next = !m[role.field];
  busy[key] = true;
  try {
    await call(API + "set_music_role", { member: m.name, role: role.id, enabled: next ? 1 : 0 });
    m[role.field] = next;
    toast(next ? { title: `${m.full_name} is now a ${role.id}` } : { title: `${role.id} removed from ${m.full_name}`, tone: "info" });
  } catch (e) {
    toastError(e);
  } finally {
    busy[key] = false;
  }
}
</script>

<template>
  <div class="min-h-full bg-[#f5f2ed]">
    <MusicHeader title="Role assignments" subtitle="Who leads the team and who leads worship" />

    <div class="mx-auto max-w-5xl space-y-5 p-4 md:p-6">
      <section class="grid gap-3 md:grid-cols-2">
        <div v-for="r in ROLES" :key="r.id" class="rounded-2xl bg-white p-4 ring-1 ring-stone-200/80">
          <div class="flex items-center justify-between">
            <p class="font-display text-base font-bold text-stone-900">{{ r.id }}s</p>
            <span class="rounded-full bg-rose-50 px-2.5 py-0.5 text-sm font-bold text-rose-800 ring-1 ring-rose-200">{{ count(r.field) }}</span>
          </div>
          <p class="mt-1 text-[13px] text-stone-500">{{ r.hint }}</p>
        </div>
      </section>

      <div v-if="loading" class="space-y-2"><Skeleton v-for="i in 5" :key="i" class="h-20 rounded-2xl" /></div>

      <template v-else>
        <section class="overflow-hidden rounded-3xl bg-white shadow-sm ring-1 ring-stone-200/80">
          <div class="flex flex-col gap-2 border-b border-stone-100 p-4 sm:flex-row sm:items-center sm:justify-between md:px-5">
            <p class="text-sm text-stone-600">Team members with a login · {{ members.length }}</p>
            <input v-model="q" class="cm-field sm:w-64" placeholder="Search name or email" />
          </div>
          <ul>
            <li v-for="m in shown" :key="m.name" class="flex flex-col gap-3 border-b border-stone-100 p-4 last:border-0 md:flex-row md:items-center md:px-5">
              <div class="flex min-w-0 flex-1 items-center gap-3">
                <MusicAvatar :id="m.name" :name="m.full_name" :size="40" />
                <div class="min-w-0">
                  <p class="truncate text-sm font-bold text-stone-900">{{ m.full_name }}</p>
                  <p class="truncate text-xs text-stone-500">{{ m.user }}</p>
                  <p class="truncate text-xs text-stone-400">
                    Plays {{ m.roles.join(" · ") || "—" }}
                  </p>
                </div>
              </div>
              <div class="flex flex-wrap gap-2">
                <button
                  v-for="r in ROLES" :key="r.id"
                  role="switch"
                  :aria-checked="m[r.field]"
                  class="inline-flex items-center gap-2.5 rounded-2xl px-3 py-2 text-sm font-semibold ring-1 transition disabled:opacity-60"
                  :class="m[r.field] ? 'bg-rose-50 text-rose-900 ring-rose-300' : 'bg-white text-stone-600 ring-stone-200 hover:ring-stone-300'"
                  :disabled="busy[m.name + r.id]"
                  @click="toggle(m, r)"
                >
                  <span class="relative h-5 w-9 rounded-full transition" :class="m[r.field] ? 'bg-rose-700' : 'bg-stone-300'">
                    <span class="absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all" :class="m[r.field] ? 'left-[18px]' : 'left-0.5'" />
                  </span>
                  {{ r.id }}
                </button>
              </div>
              <p v-if="m.is_worship_leader && !m.roles.includes('Worship Lead')" class="text-xs font-medium text-amber-700 md:hidden">
                Doesn't play Worship Lead yet — a Music Team Leader adds it in Team & KPIs.
              </p>
              <span
                v-if="m.is_worship_leader && !m.roles.includes('Worship Lead')"
                class="hidden shrink-0 rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800 ring-1 ring-amber-200 md:inline"
                title="A Music Team Leader adds the Worship Lead role in Team & KPIs"
              >No Worship Lead skill yet</span>
            </li>
            <li v-if="!shown.length" class="p-8 text-center text-sm text-stone-500">
              {{ members.length ? "Nobody matches." : "No team member has a login yet. Invite them from Team & KPIs." }}
            </li>
          </ul>
        </section>

        <section v-if="noLogin.length" class="rounded-3xl bg-white p-4 ring-1 ring-stone-200/80 md:p-5">
          <p class="text-sm font-bold text-stone-900">Need a login first · {{ noLogin.length }}</p>
          <p class="mt-0.5 text-[13px] text-stone-500">Roles go on a login. Invite these members from their card in Team & KPIs, or link their sign-up.</p>
          <div class="mt-3 flex flex-wrap gap-1.5">
            <RouterLink
              v-for="m in noLogin" :key="m.name" to="/music/team"
              class="rounded-full bg-stone-50 px-3 py-1.5 text-xs font-semibold text-stone-700 ring-1 ring-stone-200 hover:ring-rose-300"
            >{{ m.full_name }}</RouterLink>
          </div>
        </section>
      </template>
    </div>
  </div>
</template>
