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
const emit = defineEmits(["accept", "undo", "decline", "swap", "plan", "manage", "attend"]);
const ATTEND = [
  { id: "present", label: "On time", on: "bg-emerald-600 text-white", off: "text-emerald-700 hover:bg-emerald-50" },
  { id: "late", label: "Late", on: "bg-amber-500 text-white", off: "text-amber-700 hover:bg-amber-50" },
  { id: "no_show", label: "Absent", on: "bg-rose-600 text-white", off: "text-rose-700 hover:bg-rose-50" },
];
const showSongs = ref(props.featured);

const filled = computed(() => props.svc.lineup.filter((l) => l.member).length);
const songCount = computed(() => (props.svc.setlist?.items?.length || 0) + (props.svc.songs_text ? props.svc.songs_text.split("\n").filter((s) => s.trim()).length : 0));

const chipCls = (l) => {
  if (l.is_me) return "bg-rose-700 text-white ring-rose-700";
  if (!l.member) return "bg-white text-rose-700 ring-transparent border border-dashed border-rose-300";
  return l.status === "accepted" ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "bg-white text-stone-700 ring-stone-200";
};
</script>

<template>
  <article
    class="overflow-hidden rounded-3xl bg-white shadow-[0_1px_2px_rgba(28,25,23,0.05)] ring-1 transition hover:shadow-md"
    :class="svc.status === 'assigned' ? 'ring-amber-200' : 'ring-stone-200/80'"
  >
    <div class="flex gap-4 p-4 md:p-5">
      <div
        class="flex w-14 shrink-0 flex-col items-center justify-center rounded-2xl py-2 text-center"
        :class="svc.service === 'Morning' ? 'bg-rose-50 text-rose-800' : 'bg-stone-900 text-white'"
      >
        <span class="text-[10px] font-bold tracking-[0.14em] opacity-80">{{ monthShort(svc.date) }}</span>
        <span class="font-display text-2xl font-extrabold leading-none">{{ dayNum(svc.date) }}</span>
        <span class="mt-0.5 text-[10px] font-semibold opacity-70">{{ weekdayShort(svc.date) }}</span>
      </div>

      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
          <h3 class="font-display text-base font-bold text-stone-900">{{ svc.service }} worship</h3>
          <span class="text-sm text-stone-500">{{ fmtTime(svc.time) }}</span>
          <span class="text-xs font-semibold text-stone-400">· {{ relDays(svc.date) }}</span>
          <span v-if="!svc.published" class="rounded-full bg-stone-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-stone-500">Draft</span>
        </div>
        <p v-if="svc.theme || svc.sermon_title" class="mt-0.5 truncate text-[13px] text-stone-500">
          {{ [svc.theme, svc.sermon_title].filter(Boolean).join(" · ") }}
        </p>
        <div class="mt-2.5 flex flex-wrap items-center gap-2">
          <span class="inline-flex items-center rounded-xl bg-rose-700 px-3 py-1 text-sm font-bold text-white shadow-sm shadow-rose-900/20">{{ svc.role }}</span>
          <SlotStatus v-if="!svc.is_past" :status="svc.status" />
          <span v-if="svc.leading" class="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-900 ring-1 ring-inset ring-amber-300">
            <svg class="h-3 w-3" fill="currentColor" viewBox="0 0 24 24"><path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9L12 2.5z" /></svg>
            You're leading
          </span>
          <span v-if="svc.auto_filled_from_name" class="rounded-full bg-violet-50 px-2.5 py-0.5 text-[11px] font-semibold text-violet-700 ring-1 ring-inset ring-violet-200">
            Covering for {{ svc.auto_filled_from_name }}
          </span>
        </div>
      </div>
    </div>

    <!-- Actions -->
    <div v-if="!svc.is_past" class="flex flex-wrap gap-2 px-4 pb-4 md:px-5">
      <button
        v-if="svc.status === 'assigned'"
        class="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-bold text-white shadow-sm hover:bg-emerald-700 disabled:opacity-60"
        :disabled="busy"
        @click="emit('accept')"
      >
        <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
        <svg v-else class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
        I'll be there
      </button>
      <button
        v-else
        class="inline-flex items-center gap-2 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm font-semibold text-emerald-800 ring-1 ring-emerald-200 hover:bg-emerald-100"
        title="Undo accept"
        :disabled="busy"
        @click="emit('undo')"
      >
        <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
        Accepted
      </button>
      <button class="rounded-xl bg-white px-3.5 py-2.5 text-sm font-semibold text-stone-700 ring-1 ring-stone-200 hover:bg-stone-50" @click="emit('swap')">Swap</button>
      <button class="rounded-xl bg-white px-3.5 py-2.5 text-sm font-semibold text-rose-700 ring-1 ring-stone-200 hover:bg-rose-50" @click="emit('decline')">Can't make it</button>
      <button
        v-if="svc.can_plan"
        class="inline-flex items-center gap-1.5 rounded-xl bg-stone-900 px-3.5 py-2.5 text-sm font-bold text-white hover:bg-stone-700 sm:ml-auto"
        @click="emit('plan')"
      >
        <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m16.862 4.487 1.687-1.688a1.875 1.875 0 1 1 2.652 2.652L10.582 16.07a4.5 4.5 0 0 1-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 0 1 1.13-1.897l8.932-8.931Z" /></svg>
        Songs & practice
      </button>
    </div>

    <!-- Practice -->
    <div v-if="!svc.is_past && (svc.practice_datetime || svc.worship_leader_notes)" class="mx-4 mb-4 space-y-2 rounded-2xl bg-[#faf6f0] p-3 ring-1 ring-[#efe6d8] md:mx-5">
      <div v-if="svc.practice_datetime" class="flex items-center gap-2.5 text-sm">
        <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-white text-amber-700 ring-1 ring-[#efe6d8]">
          <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 6v6h4.5m4.5 0a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>
        </span>
        <span><span class="font-semibold text-stone-900">Practice</span> <span class="text-stone-600">{{ fmtPractice(svc.practice_datetime) }}<template v-if="svc.practice_location"> · {{ svc.practice_location }}</template></span></span>
      </div>
      <p v-if="svc.worship_leader_notes" class="whitespace-pre-line text-[13px] text-stone-600">{{ svc.worship_leader_notes }}</p>
    </div>

    <!-- Songs -->
    <div v-if="!svc.is_past" class="border-t border-stone-100 px-4 py-3 md:px-5">
      <button class="flex w-full items-center justify-between text-left" :aria-expanded="showSongs" @click="showSongs = !showSongs">
        <span class="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Songs <span class="text-stone-400">· {{ songCount || "none yet" }}</span></span>
        <svg class="h-4 w-4 text-stone-400 transition" :class="showSongs ? 'rotate-180' : ''" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
      </button>
      <div v-if="showSongs" class="mt-2.5">
        <SetlistPeek :setlist="svc.setlist" :songs-text="svc.songs_text" />
      </div>
    </div>

    <!-- Lineup -->
    <div class="border-t border-stone-100 bg-stone-50/60 px-4 py-3 md:px-5">
      <div class="mb-2 flex items-center justify-between">
        <span class="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Lineup</span>
        <span class="text-[11px] font-semibold" :class="filled === svc.lineup.length ? 'text-emerald-700' : 'text-amber-700'">{{ filled }}/{{ svc.lineup.length }} filled</span>
      </div>
      <!-- The worship leader manages their own lineup -->
      <ul v-if="svc.leading" class="space-y-1.5">
        <li v-for="l in svc.lineup" :key="l.role" class="flex items-center gap-2 rounded-xl bg-white px-3 py-2 ring-1 ring-stone-200">
          <span class="min-w-0 flex-1">
            <span class="block text-[10px] font-bold uppercase tracking-wide text-stone-500">{{ l.role }}</span>
            <span class="block truncate text-sm font-semibold" :class="l.member ? 'text-stone-900' : 'text-rose-700'">{{ l.is_me ? "You" : l.member ? l.member_name : "Open" }}</span>
          </span>
          <template v-if="svc.is_past">
            <span v-if="l.member && !l.is_me" class="flex shrink-0 gap-0.5 rounded-xl bg-stone-50 p-0.5 ring-1 ring-stone-200">
              <button
                v-for="a in ATTEND" :key="a.id"
                class="rounded-lg px-2 py-1 text-[11px] font-bold transition"
                :class="l.attendance === a.id ? a.on : a.off"
                :aria-pressed="l.attendance === a.id"
                @click="emit('attend', { slot: l, outcome: a.id })"
              >{{ a.label }}</button>
            </span>
          </template>
          <template v-else>
            <SlotStatus v-if="l.member" :status="l.status" size="xs" />
            <button
              v-if="!l.is_me && l.role !== 'Worship Lead'"
              class="shrink-0 rounded-lg px-2.5 py-1.5 text-xs font-bold transition"
              :class="l.member ? 'text-stone-600 hover:bg-stone-100' : 'bg-rose-700 text-white hover:bg-rose-800'"
              @click="emit('manage', l)"
            >{{ l.member ? "Change" : "Assign" }}</button>
          </template>
        </li>
      </ul>
      <div v-else class="flex flex-wrap gap-1.5">
        <span
          v-for="l in svc.lineup" :key="l.role"
          class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs ring-1 ring-inset"
          :class="chipCls(l)"
          :title="l.member ? `${l.role}: ${l.member_name} (${l.status === 'accepted' ? 'accepted' : 'waiting'})` : `${l.role}: open`"
        >
          <span class="font-semibold opacity-80">{{ l.role }}</span>
          <span class="font-bold">{{ l.is_me ? "You" : l.member ? l.member_name.split(" ")[0] : "Open" }}</span>
        </span>
      </div>
    </div>
  </article>
</template>
