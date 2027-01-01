<script setup>
/** One service the member is on: role + status, actions, practice, setlist and the full lineup. */
import { computed, ref } from "vue";
import { fmtDate, fmtPractice, fmtTime, monthShort, dayNum, weekdayShort, relDays, firstNameOf, rolesText } from "@/utils/musicFormat";
import SlotStatus from "@/components/music/SlotStatus.vue";
import SetlistPeek from "@/components/music/SetlistPeek.vue";
import { useSessionStore } from "@/stores/session";
import MusicAvatar from "@/components/MusicAvatar.vue";
import ShareLineupSheet from "@/components/music/ShareLineupSheet.vue";
import { lineupText } from "@/utils/lineupText";

const props = defineProps({
  svc: { type: Object, required: true },
  busy: { type: Boolean, default: false },
  // Is it in the member's phone calendar? See calendarState() in utils/phoneCalendar.
  calendar: { type: Object, default: () => ({ state: "new", changes: [] }) },
});
const emit = defineEmits(["accept", "decline", "swap", "manage", "decline-extra", "calendar", "reordered", "close"]);
const session = useSessionStore();
const sharing = ref(false);
// The calendar button takes the place of Accept once the member has accepted.
const CAL_BOX = "M6.75 3v2.25M17.25 3v2.25M3 18.75V7.5a2.25 2.25 0 0 1 2.25-2.25h13.5A2.25 2.25 0 0 1 21 7.5v11.25A2.25 2.25 0 0 1 18.75 21H5.25A2.25 2.25 0 0 1 3 18.75Z";
const CAL = {
  new: { mark: "M12 10.5v6m3-3H9", cls: "bg-[#0E9F6E] text-white shadow-sm hover:brightness-95", title: "Add to calendar" },
  added: { mark: "M8.75 13.5l2.25 2.25 4.25-4.5", cls: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 hover:bg-emerald-100", title: "Added to your calendar. Tap to add again" },
  changed: { mark: "M12 10.5v3.25m0 2.75v.01", cls: "bg-amber-50 text-amber-800 ring-1 ring-amber-300 hover:bg-amber-100", title: "Changed since you added it. Update your calendar" },
};
const showSongs = ref(true); // songs that are set are one tap away

const filled = computed(() => props.svc.lineup.filter((l) => l.member || l.guest).length);
const songCount = computed(() => (props.svc.setlist?.items?.length || 0) + (props.svc.songs_text ? props.svc.songs_text.split("\n").filter((s) => s.trim()).length : 0));

// Narrow columns: "Back Up Singer 1" → "Back-up 1", "Acoustic Guitar" → "Guitar".
const short = (label) => label.replace("Back Up Singer", "Back-up").replace("Acoustic Guitar", "Guitar");

// Lineup order: worship lead, keyboard, guitars, bass, beatbox, back-up singers, laptop, devotion.
const ORDER = ["Worship Lead", "Keyboard", "Acoustic Guitar", "Electric Guitar", "Bass Guitar", "Beatbox", "Drums", "Back Up Singer", "Laptop", "Devotion"];
const rank = (role) => {
  const i = ORDER.indexOf(role);
  return i < 0 ? ORDER.length - 2.5 : i; // unknown roles before Laptop/Devotion
};
const ordered = computed(() =>
  [...props.svc.lineup].sort((a, b) => rank(a.role) - rank(b.role) || (a.slot_no || 1) - (b.slot_no || 1)),
);
// One row per person: someone on Back-up 2 and Laptop shows once, with both roles,
// placed at their first role. Open slots keep a row each.
const people = computed(() => {
  const rows = [];
  const byMember = {};
  for (const l of ordered.value) {
    if (l.member && byMember[l.member]) {
      byMember[l.member].entries.push(l);
      continue;
    }
    const row = { key: l.member || `open-${l.role}-${l.slot_no || 1}`, member: l.member, member_name: l.member_name, guest: l.guest, image: l.image, is_me: l.is_me, entries: [l] };
    if (l.member) byMember[l.member] = row;
    rows.push(row);
  }
  for (const r of rows) {
    const e = r.entries;
    r.labels = e.map((x) => short(x.label || x.role));
    r.title = e.map((x) => x.label || x.role).join(" + ");
    r.status = e.every((x) => x.status === "accepted") ? "accepted" : r.member ? "assigned" : "open";
    for (const k of ["swapped_from", "covering_for", "swap_pending_to", "declined_by"]) r[k] = e.find((x) => x[k])?.[k] || null;
  }
  return rows;
});

const I = {
  check: "m4.5 12.75 6 6 9-13.5",
  clock: "M12 7.5V12l3 1.5M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z",
  x: "M6 18 18 6M6 6l12 12",
  swap: "M7.5 21 3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5",
};
const ICON = {
  accepted: { d: I.check, cls: "bg-emerald-100 text-emerald-700", title: "Accepted" },
  waiting: { d: I.clock, sw: 2.5, cls: "bg-amber-100 text-amber-700", title: "Waiting for an answer" },
  declined: { d: I.x, cls: "bg-rose-100 text-rose-700", title: "Declined" },
  swapped: { d: I.swap, cls: "bg-sky-100 text-sky-700", title: "Swapped" },
};
const LEGEND = [ICON.accepted, { ...ICON.waiting, title: "Waiting" }, ICON.declined, ICON.swapped];

// A member: their answer, plus a swap mark when they swapped in, filled in for a
// decline, or asked someone to swap. An open slot someone declined: a red mark.
function iconsOf(l) {
  if (!l.member) return l.declined_by ? [{ ...ICON.declined, title: `Declined by ${l.declined_by}` }] : [];
  const out = [];
  if (l.swapped_from) out.push({ ...ICON.swapped, title: `Swapped in for ${l.swapped_from}` });
  else if (l.covering_for) out.push({ ...ICON.declined, title: `${l.covering_for} declined; filling in` });
  else if (l.swap_pending_to) out.push({ ...ICON.swapped, cls: "bg-sky-50 text-sky-500 ring-1 ring-sky-200", title: `Asked ${l.swap_pending_to} to swap` });
  out.push(l.status === "accepted" ? ICON.accepted : ICON.waiting);
  return out;
}
function noteOf(l) {
  const first = firstNameOf;
  if (!l.member) return l.declined_by ? { text: `${first(l.declined_by)} declined`, cls: "text-rose-600" } : null;
  if (l.swapped_from) return { text: `swapped in for ${first(l.swapped_from)}`, cls: "text-sky-700" };
  if (l.covering_for) return { text: `covers ${first(l.covering_for)}`, cls: "text-rose-600" };
  if (l.swap_pending_to) return { text: `asked ${first(l.swap_pending_to)}`, cls: "text-sky-600" };
  return null;
}
</script>

<template>
  <article
    class="overflow-hidden rounded-3xl bg-white shadow-[0_1px_2px_rgba(28,25,23,0.05)] ring-1 transition hover:shadow-md"
    :class="svc.status === 'assigned' && !svc.is_past ? 'ring-amber-200/70' : 'ring-[#E7E2D8]'"
  >
    <div class="space-y-4 p-4">
      <!--
        Left: when, date badge, service and role. Right: status with the edit
        pencil (only for the service you lead), and the RSVP icons below it.
      -->
      <div class="flex items-start gap-2 sm:gap-3">
        <div class="min-w-0 flex-1 space-y-3">
          <div class="flex min-w-0 items-center gap-1.5 text-xs font-semibold text-stone-500">
            <span v-if="!svc.published" class="rounded-full bg-stone-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-stone-500">Draft</span>
            <span class="truncate">{{ !svc.published ? "· " : "" }}{{ relDays(svc.date) }}</span>
            <button
              class="-my-2 inline-flex min-h-[36px] items-center gap-1 px-1.5 text-xs font-semibold text-[#A91038] hover:underline"
              aria-expanded="true" :aria-label="`Close ${fmtDate(svc.date)} ${svc.service}`"
              @click="emit('close')"
            >
              Close
              <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 15.75 7.5-7.5 7.5 7.5" /></svg>
            </button>
          </div>
          <div class="flex items-start gap-2 sm:gap-3">
            <div
              class="flex w-14 shrink-0 flex-col max-[379px]:w-11 items-center justify-center rounded-2xl py-2 text-center"
              :class="svc.service === 'Morning' ? 'bg-rose-50 text-rose-800' : 'bg-stone-900 text-white'"
            >
              <span class="text-[10px] font-bold tracking-[0.14em] opacity-80">{{ monthShort(svc.date) }}</span>
              <span class="font-display text-2xl font-extrabold leading-none">{{ dayNum(svc.date) }}</span>
              <span class="mt-0.5 text-[10px] font-semibold opacity-70">{{ weekdayShort(svc.date) }}</span>
            </div>
            <div class="min-w-0 flex-1">
              <h3 class="font-display text-base font-bold max-[379px]:text-sm sm:text-lg leading-tight text-stone-900">{{ svc.service }} worship</h3>
              <p class="text-sm text-stone-500">{{ fmtTime(svc.time) }}</p>
            </div>
          </div>
        </div>

        <div class="flex shrink-0 flex-col items-end gap-2">
          <div class="flex items-center gap-1.5">
            <SlotStatus v-if="!svc.is_past" :status="svc.status" />
            <button
              v-if="svc.can_plan && !svc.is_past"
              class="flex h-8 w-8 items-center justify-center rounded-full bg-stone-900 text-white hover:bg-stone-700"
              title="Manage Sunday: lineup, songs and practice"
              aria-label="Manage Sunday"
              @click="emit('manage', 'lineup')"
            >
              <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m16.862 4.487 1.687-1.688a1.875 1.875 0 1 1 2.652 2.652L10.582 16.07a4.5 4.5 0 0 1-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 0 1 1.13-1.897l8.932-8.931Zm0 0L19.5 7.125" /></svg>
            </button>
          </div>
          <div class="flex items-center gap-1 sm:gap-1.5">
            <button
              class="flex h-9 w-9 items-center justify-center rounded-full border border-stone-200 bg-white text-stone-700 hover:bg-stone-50 sm:h-10 sm:w-10"
              title="Share this lineup"
              aria-label="Share this lineup"
              @click="sharing = true"
            >
              <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 15V3.75m0 0L7.75 8M12 3.75 16.25 8M4.5 13.5v4.75A2.25 2.25 0 0 0 6.75 20.5h10.5a2.25 2.25 0 0 0 2.25-2.25V13.5" /></svg>
            </button>
            <template v-if="!svc.is_past">
              <button
                v-if="svc.status === 'assigned'"
                class="flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-full bg-[#0E9F6E] text-white shadow-sm hover:brightness-95 disabled:opacity-60"
                title="I'll be there"
                aria-label="Accept: I'll be there"
                :disabled="busy"
                @click="emit('accept')"
              >
                <span v-if="busy" class="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
                <svg v-else class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
              </button>
              <button
                v-else
                class="relative flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-full"
                :class="CAL[calendar.state].cls"
                :title="CAL[calendar.state].title"
                :aria-label="CAL[calendar.state].title"
                @click="emit('calendar')"
              >
                <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" :d="CAL_BOX + CAL[calendar.state].mark" /></svg>
                <span v-if="calendar.state === 'changed'" class="absolute -right-0.5 -top-0.5 h-3 w-3 rounded-full bg-[#D97706] ring-2 ring-white" />
              </button>
              <button
                class="flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-full border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
                title="Swap with someone"
                aria-label="Swap"
                @click="emit('swap')"
              >
                <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M7.5 21 3 16.5m0 0L7.5 12M3 16.5h13.5m0-13.5L21 7.5m0 0L16.5 12M21 7.5H7.5" /></svg>
              </button>
              <button
                class="flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-full border border-stone-200 bg-white text-rose-700 hover:bg-rose-50"
                title="Can't make it"
                aria-label="Can't make it"
                @click="emit('decline')"
              >
                <svg class="h-5 w-5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" /></svg>
              </button>
            </template>
          </div>
        </div>
      </div>

      <!-- Role, extra duties, theme -->
      <div class="-mt-1 space-y-1.5">
        <div class="flex flex-wrap items-center gap-1.5">
          <span class="inline-flex items-center gap-1 rounded-full bg-[#A91038] px-3 py-1 text-sm font-bold text-white shadow-sm shadow-rose-900/20">
            <svg v-if="svc.leading" class="h-3.5 w-3.5" fill="currentColor" viewBox="0 0 24 24" aria-label="You're leading"><path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9L12 2.5z" /></svg>
            <span><span class="font-medium opacity-90">Assigned:</span> {{ rolesText(svc) }}</span>
          </span>
          <template v-if="!svc.is_past">
            <button
              v-for="x in svc.extras || []" :key="x.row_name"
              class="min-h-[28px] rounded-full bg-white px-2.5 text-xs font-semibold text-rose-700 ring-1 ring-stone-200 hover:bg-rose-50"
              :title="`Hand back ${x.role} and keep ${svc.role_label || svc.role}`"
              @click="emit('decline-extra', x)"
            >Can't do {{ x.role }}</button>
          </template>
          <span v-if="svc.auto_filled_from_name" class="rounded-full bg-violet-50 px-2.5 py-0.5 text-[11px] font-semibold text-violet-700 ring-1 ring-inset ring-violet-200">
            Covering for {{ svc.auto_filled_from_name }}
          </span>
        </div>
        <p v-if="svc.theme || svc.sermon_title" class="text-[13px] leading-snug text-stone-500">
          {{ [svc.theme, svc.sermon_title].filter(Boolean).join(" · ") }}
        </p>
      </div>

      <!-- Something changed after the member put this in their phone calendar -->
      <div v-if="!svc.is_past && svc.status === 'accepted' && calendar.state === 'changed'" class="flex items-center gap-3 rounded-2xl bg-amber-50 p-3 ring-1 ring-amber-200">
        <div class="min-w-0 flex-1 text-[13px] leading-snug text-amber-900">
          <p class="font-bold">Your phone calendar is out of date</p>
          <p v-for="c in calendar.changes" :key="c">{{ c }}.</p>
        </div>
        <button class="min-h-[40px] shrink-0 rounded-full bg-amber-800 px-4 text-xs font-bold text-white hover:bg-amber-900" @click="emit('calendar')">Update</button>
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

    <!-- Songs: no songs yet → say so (and offer "Set songs" to the leader) without a toggle -->
    <div v-if="!svc.is_past" class="border-t border-stone-100 px-4 py-3">
      <div v-if="!songCount" class="flex min-h-[32px] items-center justify-between gap-2">
        <span class="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Songs <span class="text-stone-500">· none yet</span></span>
        <button
          v-if="svc.can_plan"
          class="inline-flex min-h-[32px] items-center gap-1.5 rounded-full bg-[#A91038] px-3 text-xs font-bold text-white hover:brightness-110"
          @click="emit('manage', 'songs')"
        >
          <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4.5v15m7.5-7.5h-15" /></svg>
          Set songs
        </button>
      </div>
      <template v-else>
        <button class="flex min-h-[32px] w-full items-center justify-between text-left" :aria-expanded="showSongs" @click="showSongs = !showSongs">
          <span class="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Songs <span class="text-stone-500">· {{ songCount }}</span></span>
          <svg class="h-4 w-4 text-stone-400 transition" :class="showSongs ? 'rotate-180' : ''" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
        </button>
        <div v-if="showSongs" class="mt-2.5">
          <SetlistPeek :setlist="svc.setlist" :songs-text="svc.songs_text" :can-add="svc.can_plan"
            :reorder="svc.can_plan || session.isLeader ? { date: svc.date, service: svc.service } : null"
            @add="emit('manage', 'songs')" @reordered="(s) => emit('reordered', s)"
          />
        </div>
      </template>
    </div>

    <!-- Lineup -->
    <div class="border-t border-stone-100 bg-stone-50/60 px-4 py-3">
      <div class="mb-2.5 flex items-center justify-between">
        <span class="text-[11px] font-bold uppercase tracking-[0.12em] text-stone-500">Lineup</span>
        <span v-if="svc.led_by" class="rounded-full bg-sky-50 px-2.5 py-0.5 text-[11px] font-bold text-sky-800 ring-1 ring-inset ring-sky-200">Led by {{ svc.led_by }}</span>
        <span v-else class="text-[11px] font-semibold" :class="filled === svc.lineup.length ? 'text-emerald-700' : 'text-stone-500'">{{ filled }}/{{ svc.lineup.length }} filled</span>
      </div>
      <button
        v-if="svc.is_past && svc.can_plan"
        class="mb-3 inline-flex min-h-[44px] w-full items-center justify-center rounded-xl bg-stone-900 px-4 text-sm font-bold text-white hover:bg-stone-700 sm:w-auto"
        @click="emit('manage', 'lineup')"
      >Mark late or absent</button>
      <!-- Two columns, read top to bottom: lead, keys, guitar, bass, beatbox, singers, laptop, devotion -->
      <ul class="grid grid-flow-col grid-cols-2 gap-x-2 gap-y-1" :style="{ gridTemplateRows: `repeat(${Math.ceil(people.length / 2)}, auto)` }">
        <li
          v-for="l in people" :key="l.key"
          class="flex min-w-0 items-center gap-2 rounded-xl px-1.5 py-1"
          :class="l.is_me ? 'bg-rose-50 ring-1 ring-rose-200' : ''"
        >
          <MusicAvatar v-if="l.member" :id="l.member" :name="l.member_name" :src="l.image || ''" :size="26" />
          <MusicAvatar v-else-if="l.guest" :id="l.guest" :name="l.guest" :size="26" />
          <span v-else class="flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-full border border-dashed border-stone-300 text-xs text-stone-400">+</span>
          <span class="min-w-0 flex-1 leading-tight">
            <span class="block text-[10px] font-bold uppercase tracking-wide text-stone-500" :title="l.title">{{ l.labels.join(" · ") }}</span>
            <span class="block truncate text-[13px] font-semibold" :class="l.member || l.guest ? 'text-stone-900' : 'text-stone-500'">
              <template v-if="l.is_me">You</template>
              <template v-else-if="l.member"><span class="sm:hidden">{{ firstNameOf(l.member_name) }}</span><span class="hidden sm:inline">{{ l.member_name }}</span></template>
              <template v-else>{{ l.guest || "Open" }}</template>
            </span>
            <span v-if="noteOf(l)" class="block truncate text-[10px] font-medium" :class="noteOf(l).cls">{{ noteOf(l).text }}</span>
          </span>
          <span class="flex shrink-0 items-center -space-x-1 sm:space-x-0.5">
            <span v-for="(ic, k) in iconsOf(l)" :key="k" class="flex h-5 w-5 items-center justify-center rounded-full ring-2 ring-white sm:ring-0" :class="ic.cls" :title="ic.title" role="img" :aria-label="ic.title">
              <svg class="h-3 w-3" fill="none" stroke="currentColor" :stroke-width="ic.sw || 3" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" :d="ic.d" /></svg>
            </span>
          </span>
        </li>
      </ul>
      <p class="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-[10px] font-medium text-stone-500">
        <span v-for="k in LEGEND" :key="k.title" class="inline-flex items-center gap-1">
          <span class="flex h-3.5 w-3.5 items-center justify-center rounded-full" :class="k.cls"><svg class="h-2 w-2" fill="none" stroke="currentColor" :stroke-width="k.sw ? 3 : 3.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" :d="k.d" /></svg></span>
          {{ k.title }}
        </span>
      </p>
    </div>

    <ShareLineupSheet
      v-if="sharing"
      :text="lineupText(svc, ordered)"
      :subtitle="`${fmtDate(svc.date)} · ${svc.service}`"
      @close="sharing = false"
    />
  </article>
</template>
