<script setup>
/** Leader: one team member — KPIs, roles, time away, attendance, login invite and merge. */
import { computed, ref, watch } from "vue";
import { call } from "@/composables/useFrappeApi";
import { useSessionStore } from "@/stores/session";
import { toast, toastError } from "@/composables/useMusicToasts";
import { fmtDate, tenure, KIND_LABELS } from "@/utils/musicFormat";
import MusicSheet from "@/components/music/MusicSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";
import HeatStrip from "@/components/music/HeatStrip.vue";
import HeatLegend from "@/components/music/HeatLegend.vue";
import QuickAvailability from "@/components/music/QuickAvailability.vue";

const props = defineProps({
  m: { type: Object, required: true },
  roles: { type: Array, default: () => [] },
});
const emit = defineEmits(["close", "changed"]);
const API = "church_management.api.music_schedule.";
const session = useSessionStore();
const canEdit = computed(() => session.isLeader);

const tab = ref("overview");
const picked = ref([...props.m.roles]);
const preferred = ref(props.m.preferred_role);
const savedForm = () => ({
  first_name: props.m.firstname || "", last_name: props.m.lastname || "", nickname: props.m.nickname || "",
  contact_number: props.m.contact_number || "", email: props.m.email || "",
});
const form = ref(savedForm());
const inviteEmail = ref(props.m.email || "");
const busy = ref("");
const awayOpen = ref(false);
const mergeQ = ref("");
const mergeResults = ref([]);
const confirmRemove = ref(false);
const t = computed(() => tenure(props.m.since));

const rolesDirty = computed(() => picked.value.join() !== props.m.roles.join() || preferred.value !== props.m.preferred_role);
const cleanForm = () => Object.fromEntries(Object.entries(form.value).map(([k, v]) => [k, (v || "").trim()]));
const profileDirty = computed(() => {
  const saved = savedForm();
  return Object.entries(cleanForm()).some(([k, v]) => (k === "email" ? v.toLowerCase() !== saved[k].toLowerCase() : v !== saved[k].trim()));
});
const subtitle = computed(() => [
  props.m.legal_name && props.m.legal_name !== props.m.full_name ? props.m.legal_name : "",
  `Since ${t.value.since}`, t.value.length,
].filter(Boolean).join(" · "));

function toggle(r) {
  const i = picked.value.indexOf(r);
  if (i >= 0) {
    picked.value.splice(i, 1);
    if (preferred.value === r) preferred.value = null;
  } else picked.value.push(r);
}

async function run(key, fn, ok) {
  busy.value = key;
  try {
    await fn();
    if (ok) toast(ok);
    emit("changed");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = "";
  }
}

const saveRoles = () => run("roles", () => call(API + "update_music_member", {
  member: props.m.name, patch: JSON.stringify({ roles: picked.value, preferred: preferred.value || "" }),
}), { title: "Roles updated" });

const saveProfile = () => run("profile", () => call(API + "update_music_member", {
  member: props.m.name, patch: JSON.stringify(cleanForm()),
}), { title: "Details saved" });

const invite = () => run("invite", async () => {
  const r = await call(API + "invite_music_member", { member: props.m.name, email: inviteEmail.value });
  toast(r.created
    ? { title: "Invite sent", body: `${inviteEmail.value} got a temporary password by email.` }
    : { title: "Linked to existing login", body: "They can sign in with the password they already have." });
});

const removeAway = (u) => run("away" + u.name, () => call("church_management.api.music_team.delete_unavailability", { name: u.name }), { title: "Removed", tone: "info" });

let mt = null;
watch(mergeQ, (v) => {
  clearTimeout(mt);
  if (v.trim().length < 2) return (mergeResults.value = []);
  mt = setTimeout(async () => {
    mergeResults.value = ((await call(API + "search_church_members", { q: v }).catch(() => [])) || []).filter((r) => r.name !== props.m.name);
  }, 250);
});
const merge = (r) => {
  if (!confirm(`Merge the placeholder “${props.m.full_name}” into ${r.full_name}?\n\nIts slots, roles and history move to ${r.full_name} and the placeholder is removed. This can't be undone.`)) return;
  return doMerge(r);
};
const doMerge = (r) => run("merge", async () => {
  await call(API + "merge_music_member", { source: props.m.name, target: r.name });
  toast({ title: `Merged into ${r.full_name}`, body: "Slots, history and roles moved over." });
  emit("close");
});

const remove = () => run("remove", async () => {
  await call(API + "remove_music_member", { member: props.m.name });
  toast({ title: `${props.m.full_name} removed from the team`, tone: "info" });
  emit("close");
});

// Leader roles: the Administrator grants them, only to members with a login.
const LEAD_ROLES = [
  { id: "Music Team Leader", field: "is_music_leader", hint: "Runs the whole team" },
  { id: "Worship Leader", field: "is_worship_leader", hint: "Can lead worship and manage that lineup" },
];
const held = ref({ is_music_leader: !!props.m.is_music_leader, is_worship_leader: !!props.m.is_worship_leader });
async function setLeadRole(r) {
  const next = !held.value[r.field];
  await run("lead" + r.id, async () => {
    await call(API + "set_music_role", { member: props.m.name, role: r.id, enabled: next ? 1 : 0 });
    held.value[r.field] = next;
  }, next ? { title: `${props.m.full_name} is now a ${r.id}` } : { title: `${r.id} removed`, tone: "info" });
}

const ATT_LABEL = { present: "On time", late: "Late", no_show: "Missed", neglected: "Neglected" };
const TABS = computed(() => [
  { id: "overview", label: "Overview" },
  { id: "roles", label: "Roles" },
  { id: "away", label: "Time away" },
  ...(canEdit.value ? [{ id: "account", label: "Details & login" }] : []),
]);
</script>

<template>
  <MusicSheet :eyebrow="m.has_account ? 'Team member' : 'No login yet'" :title="m.full_name" :subtitle="subtitle" size="lg" steady @close="emit('close')">
    <div class="sticky top-0 z-10 -mx-1 mb-3 flex gap-1 overflow-x-auto bg-white px-1 pb-2 scrollbar-hide">
      <button
        v-for="x in TABS" :key="x.id"
        class="shrink-0 rounded-xl px-3.5 py-2 text-sm font-semibold transition"
        :class="tab === x.id ? 'bg-stone-900 text-white' : 'text-stone-600 hover:bg-stone-100'"
        @click="tab = x.id"
      >{{ x.label }}</button>
    </div>

    <!-- Overview -->
    <div v-if="tab === 'overview'" class="space-y-4">
      <div class="grid gap-2 sm:grid-cols-2">
        <!-- Account -->
        <div class="rounded-2xl p-3 ring-1" :class="m.has_account ? 'bg-emerald-50/70 ring-emerald-200' : 'bg-sky-50/70 ring-sky-200'">
          <p class="flex items-center gap-1.5 text-xs font-bold" :class="m.has_account ? 'text-emerald-800' : 'text-sky-800'">
            <span class="h-2 w-2 rounded-full" :class="m.has_account ? 'bg-emerald-500' : 'bg-sky-400'" />
            {{ m.has_account ? "Has a login" : "No account yet" }}
          </p>
          <p class="mt-0.5 text-sm text-stone-700" :class="m.has_account ? 'truncate' : ''">{{ m.has_account ? m.user : "They can't sign in or get notifications yet." }}</p>
          <button
            v-if="!m.has_account && canEdit"
            class="mt-1.5 text-xs font-bold text-sky-800 hover:underline"
            @click="tab = 'account'"
          >Invite them →</button>
        </div>
        <!-- Leadership -->
        <div class="rounded-2xl bg-stone-50 p-3 ring-1 ring-stone-100">
          <p class="text-xs font-bold text-stone-600">Leadership</p>
          <div v-if="session.isAdmin" class="mt-1.5 space-y-1.5">
            <button
              v-for="r in LEAD_ROLES" :key="r.id"
              role="switch"
              :aria-checked="held[r.field]"
              class="flex w-full items-center gap-2.5 rounded-xl px-2 py-1.5 text-left transition hover:bg-white disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="!m.has_account || !!busy"
              :title="m.has_account ? r.hint : 'Needs a login first'"
              @click="setLeadRole(r)"
            >
              <span class="relative h-5 w-9 shrink-0 rounded-full transition" :class="held[r.field] ? 'bg-rose-700' : 'bg-stone-300'">
                <span class="absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all" :class="held[r.field] ? 'left-[18px]' : 'left-0.5'" />
              </span>
              <span class="min-w-0">
                <span class="block text-sm font-semibold text-stone-900">{{ r.id }}</span>
                <span class="block truncate text-[11px] text-stone-500">{{ r.hint }}</span>
              </span>
            </button>
            <p v-if="!m.has_account" class="text-[11px] text-stone-500">Leader roles need a login first.</p>
            <p v-else-if="held.is_worship_leader && !m.roles.includes('Worship Lead')" class="text-[11px] font-medium text-amber-700">Add Worship Lead in Roles so they can be scheduled to lead.</p>
          </div>
          <p v-else class="mt-1 text-sm text-stone-700">
            {{ [held.is_music_leader && "Music Team Leader", held.is_worship_leader && "Worship Leader"].filter(Boolean).join(" · ") || "Team member" }}
          </p>
        </div>
      </div>
      <div class="grid grid-cols-3 gap-2 sm:grid-cols-6">
        <div v-for="k in [
          { l: 'Reliability', v: m.reliability + '%', c: m.reliability >= 90 ? 'text-emerald-700' : m.reliability >= 75 ? 'text-amber-700' : 'text-rose-700' },
          { l: 'Attendance', v: m.attendance_rate == null ? '—' : m.attendance_rate + '%' },
          { l: 'Declines', v: m.rejects },
          { l: 'Late', v: m.late },
          { l: 'Missed', v: m.no_show + m.neglected },
          { l: 'Fill-ins', v: m.filled_in },
        ]" :key="k.l" class="rounded-2xl bg-stone-50 p-3 text-center ring-1 ring-stone-100">
          <p class="font-display text-lg font-bold" :class="k.c || 'text-stone-900'">{{ k.v }}</p>
          <p class="text-[11px] font-semibold text-stone-500">{{ k.l }}</p>
        </div>
      </div>
      <div>
        <p class="mb-2 flex items-center justify-between text-xs font-semibold text-stone-500">
          <span>Last 12 services</span>
          <span :class="m.needs_rest ? 'text-amber-700' : 'text-emerald-700'">{{ m.needs_rest ? "Needs rest" : "Fresh" }} · {{ m.streak }} in a row</span>
        </p>
        <HeatStrip :history="m.history" />
        <HeatLegend class="mt-2" />
      </div>
      <div>
        <p class="mb-2 text-xs font-semibold text-stone-500">Recent slots</p>
        <ul v-if="m.recent_slots.length" class="divide-y divide-stone-100 rounded-2xl ring-1 ring-stone-100">
          <li v-for="r in m.recent_slots" :key="r.row_name" class="flex items-center justify-between gap-2 px-3 py-2 text-sm">
            <span class="text-stone-700">{{ fmtDate(r.date) }} · {{ r.service }} · <b>{{ r.role }}</b></span>
            <span class="text-xs font-semibold" :class="!r.attendance ? 'text-stone-500' : r.attendance === 'present' ? 'text-emerald-700' : r.attendance === 'late' ? 'text-amber-700' : 'text-rose-700'">{{ ATT_LABEL[r.attendance] || "Not logged" }}</span>
          </li>
        </ul>
        <p v-else class="text-sm text-stone-500">No past slots yet.</p>
        <p class="mt-2 text-xs text-stone-500">Log attendance on past services in Lineups. Until it's logged, a scheduled service counts as served.</p>
      </div>
    </div>

    <!-- Roles -->
    <div v-else-if="tab === 'roles'">
      <p class="mb-3 text-sm text-stone-500">Tap to toggle a role, then ★ the preferred one.</p>
      <div class="grid gap-2 sm:grid-cols-2">
        <div
          v-for="r in roles" :key="r"
          class="flex items-center rounded-2xl p-1 pl-3 ring-1"
          :class="picked.includes(r) ? 'bg-rose-50 ring-rose-300' : 'ring-stone-200'"
        >
          <button class="flex-1 py-2 text-left text-sm font-semibold" :class="picked.includes(r) ? 'text-rose-900' : 'text-stone-600'" :disabled="!canEdit" @click="toggle(r)">{{ r }}</button>
          <button
            class="flex h-11 w-11 items-center justify-center rounded-xl text-lg"
            :class="preferred === r ? 'text-amber-500' : 'text-stone-300 hover:text-amber-400'"
            :disabled="!canEdit"
            :aria-label="`Preferred: ${r}`"
            @click="picked.includes(r) || picked.push(r); preferred = preferred === r ? null : r"
          >★</button>
        </div>
      </div>
    </div>

    <!-- Away -->
    <div v-else-if="tab === 'away'" class="space-y-2">
      <ul v-if="m.unavailability.length" class="space-y-2">
        <li v-for="u in m.unavailability" :key="u.name" class="flex items-center gap-3 rounded-2xl bg-stone-50 p-3 ring-1 ring-stone-100">
          <span class="flex-1 text-sm">
            <b>{{ u.date === u.to_date ? fmtDate(u.date) : `${fmtDate(u.date)} – ${fmtDate(u.to_date)}` }}</b>
            <span class="block text-xs text-stone-500">{{ KIND_LABELS[u.kind] || u.kind }}<template v-if="u.reason"> · {{ u.reason }}</template></span>
          </span>
          <button v-if="canEdit" class="text-xs font-semibold text-rose-700 hover:underline" :disabled="!!busy" @click="removeAway(u)">Remove</button>
        </li>
      </ul>
      <p v-else class="rounded-2xl border-2 border-dashed border-stone-200 p-5 text-center text-sm text-stone-500">Available for every upcoming service.</p>
      <button v-if="canEdit" class="w-full rounded-2xl bg-rose-700 py-2.5 text-sm font-bold text-white hover:bg-rose-800" @click="awayOpen = true">+ Mark dates away</button>
    </div>

    <!-- Account -->
    <div v-else-if="tab === 'account'" class="space-y-5">
      <div class="grid grid-cols-2 gap-3">
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">First name</span><input v-model="form.first_name" class="cm-field" autocomplete="off" /></label>
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">Last name</span><input v-model="form.last_name" class="cm-field" autocomplete="off" /></label>
        <label class="col-span-2 block">
          <span class="mb-1 block text-xs font-semibold text-stone-600">Nickname <span class="font-normal text-stone-500">· the name the team sees; leave empty to use their full name</span></span>
          <input v-model="form.nickname" class="cm-field" autocomplete="off" />
        </label>
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">Mobile</span><input v-model="form.contact_number" class="cm-field" inputmode="tel" autocomplete="off" /></label>
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">Email</span><input v-model="form.email" class="cm-field" type="email" autocomplete="off" /></label>
      </div>
      <button class="rounded-xl bg-rose-700 px-4 py-2 text-sm font-bold text-white hover:bg-rose-800 disabled:bg-stone-200 disabled:text-stone-500" :disabled="!!busy || !profileDirty" @click="saveProfile">Save details</button>

      <div class="rounded-2xl p-4 ring-1" :class="m.has_account ? 'bg-emerald-50 ring-emerald-200' : 'bg-sky-50 ring-sky-200'">
        <template v-if="m.has_account">
          <p class="text-sm font-bold text-emerald-900">Has a login</p>
          <p class="mt-0.5 text-sm text-emerald-800">{{ m.email }} — they see their schedule and get notifications.</p>
        </template>
        <template v-else>
          <p class="text-sm font-bold text-sky-900">Give them a login</p>
          <p class="mt-0.5 text-sm text-sky-800">They get an email with a temporary password. If they already have an account with this email, it's linked instead. If they sign up on their own, link the sign-up to this record in Sign-ups.</p>
          <div class="mt-3 flex gap-2">
            <input v-model="inviteEmail" type="email" class="cm-field flex-1" placeholder="their@email.com" />
            <button class="shrink-0 rounded-xl bg-sky-700 px-4 text-sm font-bold text-white hover:bg-sky-800 disabled:opacity-50" :disabled="!!busy || !inviteEmail.includes('@')" @click="invite">Invite</button>
          </div>
        </template>
      </div>

      <div v-if="m.is_placeholder" class="rounded-2xl bg-stone-50 p-4 ring-1 ring-stone-200">
        <p class="text-sm font-bold text-stone-900">Merge into their church record</p>
        <p class="mt-0.5 text-sm text-stone-600">This person was added with a temporary record. If they have a real church member record (envelope), merge them — their slots, history and roles move over.</p>
        <input v-model="mergeQ" class="cm-field mt-3" placeholder="Search by name or envelope #" />
        <ul v-if="mergeResults.length" class="mt-2 space-y-1">
          <li v-for="r in mergeResults" :key="r.name" class="flex items-center gap-2 rounded-xl bg-white p-2 ring-1 ring-stone-200">
            <span class="flex-1 text-sm font-semibold">{{ r.full_name }} <span class="font-mono text-xs text-stone-500">{{ r.envelope_number }}</span></span>
            <button class="rounded-lg bg-stone-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-stone-700" :disabled="!!busy" @click="merge(r)">Merge here</button>
          </li>
        </ul>
      </div>

      <div class="border-t border-stone-100 pt-4">
        <button v-if="!confirmRemove" class="text-sm font-semibold text-rose-700 hover:underline" @click="confirmRemove = true">Remove from music team…</button>
        <div v-else class="flex flex-wrap items-center gap-2 rounded-2xl bg-rose-50 p-3 ring-1 ring-rose-200">
          <span class="flex-1 text-sm text-rose-900">Remove all their roles? Their history stays; future slots aren't touched.</span>
          <button class="rounded-xl px-3 py-2 text-sm font-semibold text-stone-600" @click="confirmRemove = false">Keep</button>
          <button class="rounded-xl bg-rose-700 px-3 py-2 text-sm font-bold text-white" :disabled="!!busy" @click="remove">Remove</button>
        </div>
      </div>
    </div>

    <template v-if="tab === 'roles' && canEdit" #footer>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="picked = [...m.roles]; preferred = m.preferred_role">Reset</button>
      <button
        class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-rose-800 disabled:bg-stone-200 disabled:text-stone-500"
        :disabled="!rolesDirty || !picked.length || busy === 'roles'"
        @click="saveRoles"
      >Save roles</button>
    </template>
  </MusicSheet>

  <QuickAvailability v-if="awayOpen" :member="m.name" :member-name="m.full_name" for-leader @close="awayOpen = false" @saved="emit('changed')" />
</template>
