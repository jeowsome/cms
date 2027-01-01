<script setup>
/** One service as a single line on My schedule: when, which role, and the answer. Tap it to open the full card. */
import { dayNum, fmtDate, fmtTime, monthShort, rolesText, weekdayShort } from "@/utils/musicFormat";

defineProps({
  svc: { type: Object, required: true },
  busy: { type: Boolean, default: false },
  calendarChanged: { type: Boolean, default: false }, // the phone calendar is out of date for it
});
defineEmits(["open", "accept"]);
</script>

<template>
  <div
    class="flex items-center gap-1 rounded-2xl bg-white pr-2 ring-1 transition hover:shadow-sm"
    :class="svc.status === 'assigned' && !svc.is_past ? 'ring-amber-300' : 'ring-[#E7E2D8]'"
  >
    <button
      class="flex min-h-[64px] min-w-0 flex-1 items-center gap-3 rounded-2xl p-2 text-left"
      aria-expanded="false"
      :aria-label="`Open ${fmtDate(svc.date)} ${svc.service}, assigned: ${rolesText(svc)}`"
      @click="$emit('open')"
    >
      <span
        class="flex w-12 shrink-0 flex-col items-center rounded-xl py-1.5 text-center"
        :class="svc.service === 'Morning' ? 'bg-rose-50 text-rose-800' : 'bg-stone-900 text-white'"
      >
        <span class="text-[9px] font-bold tracking-wider opacity-80">{{ monthShort(svc.date) }}</span>
        <span class="font-display text-lg font-extrabold leading-none">{{ dayNum(svc.date) }}</span>
        <span class="mt-0.5 text-[9px] font-semibold opacity-70">{{ weekdayShort(svc.date) }}</span>
      </span>
      <span class="min-w-0 flex-1">
        <span class="block text-[13px] leading-snug text-stone-500">{{ svc.service }} · {{ fmtTime(svc.time) }}<template v-if="!svc.published"> · Draft</template></span>
        <span class="block text-sm leading-snug text-stone-700">
          <svg v-if="svc.leading" class="mr-0.5 inline h-3.5 w-3.5 -translate-y-px text-[#A91038]" fill="currentColor" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5l2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.3l-5.8 3.1 1.1-6.5L2.6 9.3l6.5-.9L12 2.5z" /></svg>
          Assigned: <b class="font-bold text-stone-900">{{ rolesText(svc) }}</b>
        </span>
        <span v-if="calendarChanged" class="block text-xs font-semibold text-amber-800">Phone calendar out of date</span>
      </span>
      <span v-if="svc.status === 'accepted' && !svc.is_past" class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-700" role="img" aria-label="Accepted">
        <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="3" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
      </span>
      <svg class="h-4 w-4 shrink-0 text-stone-400" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
    </button>
    <button
      v-if="svc.status === 'assigned' && !svc.is_past"
      class="min-h-[44px] shrink-0 rounded-full bg-[#0E9F6E] px-4 text-sm font-bold text-white hover:brightness-95 disabled:opacity-60"
      :aria-label="`Accept ${fmtDate(svc.date)} ${svc.service}, ${rolesText(svc)}`"
      :disabled="busy"
      @click="$emit('accept')"
    >Accept</button>
  </div>
</template>
