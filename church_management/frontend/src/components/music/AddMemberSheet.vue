<script setup>
/**
 * Leader: put someone on the music team without them signing up. Pick an
 * existing church member, or create a new record (envelope MT-####) that is
 * linked to their login later — by invite, by their sign-up, or by merging.
 */
import { ref, watch } from "vue";
import { call } from "@/composables/useFrappeApi";
import { toast, toastError } from "@/composables/useMusicToasts";
import MusicSheet from "@/components/music/MusicSheet.vue";
import MusicAvatar from "@/components/MusicAvatar.vue";

const props = defineProps({ roles: { type: Array, default: () => [] } });
const emit = defineEmits(["close", "done"]);
const API = "church_management.api.music_schedule.";

const q = ref("");
const results = ref([]);
const existing = ref(null);
const first = ref("");
const last = ref("");
const contact = ref("");
const email = ref("");
const picked = ref([]);
const preferred = ref(null);
const busy = ref(false);

let t = null;
watch(q, (v) => {
  clearTimeout(t);
  if (v.trim().length < 2) {
    results.value = [];
    return;
  }
  t = setTimeout(async () => {
    try {
      results.value = await call(API + "search_church_members", { q: v });
    } catch {
      results.value = [];
    }
  }, 250);
});

function useExisting(r) {
  existing.value = r;
  q.value = "";
  results.value = [];
}
function startNew() {
  const parts = q.value.trim().split(/\s+/);
  first.value = parts.shift() || "";
  last.value = parts.join(" ");
  existing.value = { new: true };
  q.value = "";
  results.value = [];
}
function toggle(r) {
  const i = picked.value.indexOf(r);
  if (i >= 0) {
    picked.value.splice(i, 1);
    if (preferred.value === r) preferred.value = null;
  } else picked.value.push(r);
}
function star(r) {
  if (!picked.value.includes(r)) picked.value.push(r);
  preferred.value = preferred.value === r ? null : r;
}

async function save() {
  busy.value = true;
  try {
    await call(API + "create_music_member", {
      church_member: existing.value?.new ? "" : existing.value?.name,
      first_name: first.value,
      last_name: last.value,
      contact_number: contact.value,
      email: email.value,
      roles: JSON.stringify(picked.value),
      preferred: preferred.value || "",
    });
    toast({ title: "Added to the music team", body: "They can be scheduled now. Invite them to log in any time." });
    emit("done");
    emit("close");
  } catch (e) {
    toastError(e);
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <MusicSheet eyebrow="Team" title="Add a team member" subtitle="No account needed — they can be scheduled right away and linked to a login later." @close="emit('close')">
    <!-- Step 1: who -->
    <div v-if="!existing">
      <input v-model="q" class="cm-field" placeholder="Search church members by name or envelope #" autofocus />
      <ul v-if="results.length" class="mt-2 space-y-1">
        <li v-for="r in results" :key="r.name">
          <button
            class="flex w-full items-center gap-3 rounded-2xl p-2.5 text-left ring-1 ring-stone-200 hover:ring-rose-300 disabled:opacity-50"
            :disabled="!!r.on_team"
            @click="useExisting(r)"
          >
            <MusicAvatar :id="r.name" :name="r.full_name" :src="r.image || ''" :size="32" />
            <span class="flex-1 text-sm font-semibold text-stone-900">{{ r.full_name }}</span>
            <span class="font-mono text-xs text-stone-500">{{ r.envelope_number }}</span>
            <span v-if="r.on_team" class="text-xs font-semibold text-stone-500">On team</span>
          </button>
        </li>
      </ul>
      <button
        class="mt-3 w-full rounded-2xl border-2 border-dashed border-rose-200 p-3 text-sm font-semibold text-rose-700 hover:bg-rose-50"
        @click="startNew"
      >{{ q.trim() ? `+ Add “${q.trim()}” as a new person` : "+ Not a church member yet? Add a new person" }}</button>
    </div>

    <!-- Step 2: details + roles -->
    <div v-else class="space-y-4">
      <div v-if="!existing.new" class="flex items-center gap-3 rounded-2xl bg-stone-50 p-3 ring-1 ring-stone-100">
        <MusicAvatar :id="existing.name" :name="existing.full_name" :src="existing.image || ''" :size="36" />
        <span class="flex-1"><span class="block text-sm font-semibold">{{ existing.full_name }}</span><span class="block font-mono text-xs text-stone-500">{{ existing.envelope_number }}</span></span>
        <button class="text-xs font-semibold text-stone-500 hover:text-stone-800" @click="existing = null">Change</button>
      </div>
      <div v-else class="grid grid-cols-2 gap-3">
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">First name</span><input v-model="first" class="cm-field" /></label>
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">Last name</span><input v-model="last" class="cm-field" /></label>
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">Mobile (optional)</span><input v-model="contact" class="cm-field" inputmode="tel" /></label>
        <label class="block"><span class="mb-1 block text-xs font-semibold text-stone-600">Email (optional)</span><input v-model="email" class="cm-field" type="email" /></label>
        <p class="col-span-2 text-xs text-stone-500">Saved with a temporary envelope number (MT-…). If they turn out to have a church record, merge them from their team card.</p>
      </div>

      <div>
        <span class="mb-1.5 block text-xs font-semibold text-stone-600">Roles they play <span class="font-normal text-stone-500">· click ★ to mark the preferred one</span></span>
        <div class="flex flex-wrap gap-2">
          <span
            v-for="r in roles" :key="r"
            class="group inline-flex items-center rounded-full ring-1 transition"
            :class="picked.includes(r) ? 'bg-rose-700 text-white ring-rose-700' : 'bg-white text-stone-600 ring-stone-200 hover:ring-stone-300'"
          >
            <button class="py-2 pl-3.5 pr-1.5 text-sm font-semibold" :aria-pressed="picked.includes(r)" @click="toggle(r)">{{ r }}</button>
            <button
              class="mr-1 flex h-7 w-7 items-center justify-center rounded-full transition"
              :class="[
                preferred === r ? 'text-amber-300' : picked.includes(r) ? 'text-white/60 hover:text-amber-200' : 'text-stone-300 hover:text-amber-500',
                preferred === r ? '' : 'sm:opacity-0 sm:group-hover:opacity-100 sm:focus:opacity-100',
              ]"
              :aria-label="preferred === r ? `${r} is preferred` : `Make ${r} the preferred role`"
              :title="preferred === r ? 'Preferred role' : 'Make preferred'"
              @click="star(r)"
            >
              <svg class="h-4 w-4" :fill="preferred === r ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.48 3.499a.562.562 0 0 1 1.04 0l2.125 5.111a.563.563 0 0 0 .475.345l5.518.442c.499.04.701.663.321.988l-4.204 3.602a.563.563 0 0 0-.182.557l1.285 5.385a.562.562 0 0 1-.84.61l-4.725-2.885a.562.562 0 0 0-.586 0L6.982 20.54a.562.562 0 0 1-.84-.61l1.285-5.386a.562.562 0 0 0-.182-.557l-4.204-3.602a.562.562 0 0 1 .321-.988l5.518-.442a.563.563 0 0 0 .475-.345L11.48 3.5Z" /></svg>
            </button>
          </span>
        </div>
      </div>
    </div>

    <template #footer>
      <button class="rounded-xl px-4 py-2.5 text-sm font-semibold text-stone-600 hover:bg-stone-100" @click="emit('close')">Cancel</button>
      <button
        v-if="existing"
        class="inline-flex items-center gap-2 rounded-xl bg-rose-700 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-rose-800 disabled:opacity-50"
        :disabled="busy || !picked.length || (existing.new && !first.trim())"
        @click="save"
      >
        <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        Add to team
      </button>
    </template>
  </MusicSheet>
</template>
