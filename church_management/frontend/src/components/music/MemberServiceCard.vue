<script setup>
/** One service the member is on: role + status, actions, practice, setlist and the full lineup. */
import { computed, ref } from "vue";
import { fmtPractice, fmtTime, monthShort, dayNum, weekdayShort, relDays } from "@/utils/musicFormat";
import SlotStatus from "@/components/music/SlotStatus.vue";
import SetlistPeek from "@/components/music/SetlistPeek.vue";

const props = defineProps({
  svc: { type: Object, required: true },
  busy: { type: Boolean, default: false },
  featured: { type: Boolean, default: false },
});
const emit = defineEmits(["accept", "undo", "decline", "swap", "manage", "decline-extra"]);
const showSongs = ref(props.featured);

const filled = computed(() => props.svc.lineup.filter((l) => l.member).length);
const songCount = computed(() => (props.svc.setlist?.items?.length || 0) + (props.svc.songs_text ? props.svc.songs_text.split("\n").filter((s) => s.trim()).length : 0));

// Filled: burgundy for you, soft green when accepted, white while waiting.
// Open slots stay neutral (light dashed) so they don't read as errors.
const chipCls = (l) => {
  if (l.is_me) return "bg-rose-700 text-white";
  if (!l.member) return "border border-dashed border-stone-300 bg-white";
  return l.status === "accepted"
    ? "bg-emerald-50 text-emerald-800 ring-1 ring-inset ring-emerald-200"
    : "bg-white text-stone-700 ring-1 ring-inset ring-stone-200";
};
</script>

<template>
  <article
    class="overflow-hidden rounded-3xl bg-white shadow-[0_1px_2px_rgba(28,25,23,0.05)] ring-1 transition hover:shadow-md"
    :class="svc.status === 'assigned' && !svc.is_past ? 'ring-amber-200/70' : 'ring-stone-200'"
  >
    <div class="space-y-4 p-4">
      <!-- Meta row: draft + when on the left, status on the right -->
      <div class="flex items-center justify-between gap-2">
        <div class="flex min-w-0 items-center gap-1.5 text-xs font-semibold text-stone-500">
          <span v-if="!svc.published" class="rounded-full bg-stone-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-stone-500">Draft</span>
          <span class="truncate">{{ !svc.published ? "· " : "" }}{{ relDays(svc.date) }}</span>
        </div>
        <SlotStatus v-if="!svc.is_past" :status="svc.status" />
      </div>

      <!-- Date badge + title, time and role -->
      <div class="flex items-start gap-3">
        <div
          class="flex w-14 shrink-0 flex-col items-center justify-center rounded-2xl py-2 text-center"
          :class="svc.service === 'Morning' ? 'bg-rose-50 text-rose-800' : 'bg-stone-900 text-white'"
        >
          <span class="text-[10px] font-bold tracking-[0.14em] opacity-80">{{ monthShort(svc.date) }}</span>
          <span class="font-display text-2xl font-extrabold leading-none">{{ dayNum(svc.date) }}</span>
          <span class="mt-0.5 text-[10px] font-semibold opacity-70">{{ weekdayShort(svc.date) }}</span>
        </div>
        <div class="min-w-0 flex-1">
          <h3 class="font-display text-lg font-bold leading-tight text-stone-900">{{ svc.service }} worship</h3>
          <p class="text-sm text-stone-500">{{ fmtTime(svc.time) }}</p>
          <div class="mt-2 flex flex-wrap items-center gap-1.5">
            <span class="inline-flex items-center gap-1 rounded-full bg-rose-700 px-3 py-1 text-sm font-bold text-white shadow-sm shadow-rose-900/20">
              <svg v-if="svc.leading" class="h-3.5 w-3.5" fill="currentColor" viewBox="0 0 24 24" aria-label="You're leading"><path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9L12 2.5z" /></svg>
              {{ svc.role_label || svc.role }}
            </span>
            <span
              v-for="x in svc.extras || []" :key="x.row_name"
              class="inline-flex items-center gap-1 rounded-full bg-white py-0.5 pl-2.5 pr-1 text-xs font-semibold text-stone-800 ring-1 ring-stone-200"
              :title="`Extra duty on top of ${svc.role_label || svc.role}`"
            >
              + {{ x.role }}
              <button
                v-if="!svc.is_past"
                class="rounded-full px-1.5 py-0.5 text-[11px] font-bold text-rose-700 hover:bg-rose-50"
                :aria-label="`Hand back ${x.role}`"
                @click="emit('decline-extra', x)"
              >Can't</button>
            </span>
            <span v-if="svc.auto_filled_from_name" class="rounded-full bg-violet-50 px-2.5 py-0.5 text-[11px] font-semibold text-violet-700 ring-1 ring-inset ring-violet-200">
              Covering for {{ svc.auto_filled_from_name }}
            </span>
          </div>
          <p v-if="svc.theme || svc.sermon_title" class="mt-1.5 text-[13px] leading-snug text-stone-500">
            {{ [svc.theme, svc.sermon_title].filter(Boolean).join(" · ") }}
          </p>
        </div>
      </div>

      <!-- RSVP, then the leader action set apart -->
      <div v-if="!svc.is_past" class="space-y-3">
        <div class="grid grid-cols-2 gap-2 sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)]">
          <button
            v-if="svc.status === 'assigned'"
            class="col-span-2 inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 text-sm font-bold text-white shadow-sm hover:bg-emerald-700 disabled:opacity-60 sm:col-span-1"
            :disabled="busy"
            @click="emit('accept')"
          >
            <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
            <svg v-else class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
            I'll be there
          </button>
          <button
            v-else
            class="col-span-2 inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-emerald-50 px-4 text-sm font-semibold text-emerald-800 ring-1 ring-emerald-200 hover:bg-emerald-100 disabled:opacity-60 sm:col-span-1"
            title="Tap to undo"
            :disabled="busy"
            @click="emit('undo')"
          >
            <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
            Accepted
          </button>
          <button class="min-h-[44px] rounded-xl border border-stone-200 bg-white px-3 text-sm font-semibold text-stone-700 hover:bg-stone-50" @click="emit('swap')">Swap</button>
          <button class="min-h-[44px] rounded-xl border border-stone-200 bg-white px-3 text-sm font-semibold text-rose-700 hover:bg-rose-50" @click="emit('decline')">Can't make it</button>
        </div>
        <div v-if="svc.can_plan" class="border-t border-stone-100 pt-3">
          <button
            class="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl bg-stone-900 px-4 text-sm font-bold text-white hover:bg-stone-700 sm:w-auto"
            @click="emit('manage', 'lineup')"
          >
            <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M10.5 6h9.75M10.5 6a1.5 1.5 0 1 1-3 0m3 0a1.5 1.5 0 1 0-3 0M3.75 6H7.5m3 12h9.75m-9.75 0a1.5 1.5 0 0 1-3 0m3 0a1.5 1.5 0 0 0-3 0m-3.75 0H7.5m9-6h3.75m-3.75 0a1.5 1.5 0 0 1-3 0m3 0a1.5 1.5 0 0 0-3 0m-9.75 0h9.75" /></svg>
            Manage Sunday
          </button>
        </div>
      </div>

      <!-- Practice -->
      <div v-if="!svc.is_past && (svc.practice_datetime || svc.worship_leader_notes)" class="space-y-2 rounded-2xl bg-[#faf6f0] p-3 ring-1 ring-[#efe6d8]">
        <div v-if="svc.practice_datetime" class="flex items-center gap-3">
          <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-amber-700 ring-1 ring-[#efe6d8]">
            <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>
          </span>
          <p class="min-w-0 text-sm leading-snug">
            <span class="font-semibold text-stone-900">Practice</span>
            <span class="text-stone-600"> · {{ fmtPractice(svc.practice_datetime) }}<template v-if="svc.practice_location"> · {{ svc.practice_location }}</template></span>
          </p>
        </div>
        <p v-if="svc.worship_leader_notes" class="whitespace-pre-line text-[13px] text-stone-600">{{ svc.worship_leader_notes }}</p>
      </div>
    </div>

    <!-- Songs -->
    <div v-if="!svc.is_past" class="border-t border-stone-100 px-4 py-3">
      <button class="flex min-h-[32px] w-full items-center justify-between text-left" :aria-expanded="showSongs" @click="showSongs = !showSongs">
        <span class="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Songs <span class="text-stone-400">· {{ songCount || "none yet" }}</span></span>
        <svg class="h-4 w-4 text-stone-400 transition" :class="showSongs ? 'rotate-180' : ''" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
      </button>
      <div v-if="showSongs" class="mt-2.5">
        <SetlistPeek :setlist="svc.setlist" :songs-text="svc.songs_text" :can-add="svc.can_plan" @add="emit('manage', 'songs')" />
      </div>
    </div>

    <!-- Lineup -->
    <div class="border-t border-stone-100 bg-stone-50/60 px-4 py-3">
      <div class="mb-2.5 flex items-center justify-between">
        <span class="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Lineup</span>
        <span class="text-[11px] font-semibold" :class="filled === svc.lineup.length ? 'text-emerald-700' : 'text-stone-500'">{{ filled }}/{{ svc.lineup.length }} filled</span>
      </div>
      <button
        v-if="svc.is_past && svc.can_plan"
        class="mb-3 inline-flex min-h-[44px] w-full items-center justify-center rounded-xl bg-stone-900 px-4 text-sm font-bold text-white hover:bg-stone-700 sm:w-auto"
        @click="emit('manage', 'lineup')"
      >Mark late or absent</button>
      <div class="flex flex-wrap gap-1.5">
        <span
          v-for="l in svc.lineup" :key="l.role + (l.slot_no || 1)"
          class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs"
          :class="chipCls(l)"
          :title="l.member ? `${l.label || l.role}: ${l.member_name} (${l.status === 'accepted' ? 'accepted' : 'waiting'})` : `${l.label || l.role}: open`"
        >
          <span class="font-semibold" :class="l.is_me ? 'opacity-80' : l.member ? 'opacity-80' : 'text-stone-700'">{{ l.label || l.role }}</span>
          <span v-if="l.is_me || l.member" class="font-bold">{{ l.is_me ? "You" : l.member_name.split(" ")[0] }}</span>
          <span v-else class="font-medium text-stone-400">+ Open</span>
        </span>
      </div>
    </div>
  </article>
</template>
