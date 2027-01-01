<script setup>
import { computed } from "vue";
import AppButton from "@/components/AppButton.vue";
import DeptBadge from "@/components/DeptBadge.vue";
import EventTag from "@/components/EventTag.vue";
import MarkdownView from "@/components/MarkdownView.vue";
import TentativeTag from "@/components/TentativeTag.vue";
import { PART_OF_SERVICE, REPLACES, deptColor, fmtDate, fmtRange, fmtRuns, fmtTime } from "@/utils/calendar";

/** The picked day (or days), stuck to the bottom of the screen: services,
 * holidays and events. The calendar hides it when nothing is picked. */
const props = defineProps({
  // [{ date, items, services, holiday }]
  days: { type: Array, required: true },
  minimized: { type: Boolean, default: false },
  picking: { type: Boolean, default: false }, // tapping days adds them
  planner: { type: Boolean, default: false },
  signedIn: { type: Boolean, default: false },
  canEdit: { type: Boolean, default: false },
});
const emit = defineEmits(["update:minimized", "update:picking", "open", "add"]);

const dates = computed(() => props.days.map((d) => d.date));
const count = computed(() => new Set(props.days.flatMap((d) => d.items.map((a) => a.name))).size);
const heading = computed(() =>
  dates.value.length === 1
    ? fmtDate(dates.value[0], { weekday: "long", month: "long", day: "numeric" })
    : `${dates.value.length} days: ${fmtRuns(dates.value)}`);
</script>

<template>
  <section class="sticky z-20 mt-4 bg-white rounded-2xl border border-gray-200 shadow-[0_-8px_24px_-12px_rgba(15,23,42,0.25)] flex flex-col max-h-[45vh] md:max-h-[40vh]" aria-label="Selected days">
    <div class="flex flex-wrap items-center gap-2 px-3 py-2">
      <button type="button" class="inline-flex items-center justify-center gap-1.5 h-10 min-w-[2.5rem] px-2.5 rounded-xl border border-gray-200 bg-white text-xs font-semibold text-gray-700 hover:bg-gray-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
              :aria-expanded="!minimized" :aria-label="minimized ? 'Show the day' : 'Minimize'" @click="emit('update:minimized', !minimized)">
        <svg class="w-5 h-5 transition-transform" :class="minimized ? 'rotate-180' : ''" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" /></svg>
        <span class="hidden sm:inline">{{ minimized ? "Show" : "Minimize" }}</span>
      </button>
      <div class="min-w-0 flex-1">
        <h3 class="text-sm font-bold leading-tight text-gray-900 line-clamp-2" :title="heading">{{ heading }}</h3>
        <p class="text-xs text-gray-500">{{ count }} {{ count === 1 ? "event" : "events" }}</p>
      </div>
      <template v-if="canEdit">
        <AppButton size="sm" variant="secondary" class="h-9" :class="picking ? '!bg-brand-50 !border-brand-300 !text-brand-800' : ''" :aria-pressed="picking" @click="emit('update:picking', !picking)">{{ picking ? "Done picking" : "Pick more days" }}</AppButton>
        <AppButton size="sm" class="h-9" @click="emit('add')">+ Add</AppButton>
      </template>
    </div>
    <div v-if="!minimized" class="px-4 pb-3 overflow-y-auto overscroll-contain">
      <div v-for="d in days" :key="d.date" :class="days.length > 1 ? 'pt-2 pb-1 border-t border-gray-100' : ''">
        <p v-if="days.length > 1" class="text-xs font-bold text-gray-700">{{ fmtDate(d.date, { weekday: "short", month: "short", day: "numeric" }) }}</p>
        <p v-if="d.holiday" class="text-xs py-1 font-semibold text-red-600">🇵🇭 {{ d.holiday }}</p>
        <p v-for="s in d.services" :key="s.name" class="text-xs py-1" :class="s.replacedBy ? 'text-gray-400 line-through' : 'text-gray-600'">
          ⛪ {{ fmtTime(s.start_time) }}–{{ fmtTime(s.end_time) }} {{ s.name }}<span v-if="s.replacedBy"> — replaced by {{ s.replacedBy }}</span>
        </p>
        <p v-if="!d.items.length && !d.services.length && !d.holiday" class="text-sm text-gray-500 py-1">Nothing scheduled.</p>
        <ul class="divide-y divide-gray-100">
          <li v-for="a in d.items" :key="a.name">
            <button class="w-full text-left py-2 flex items-start gap-3 hover:bg-gray-50 rounded-lg px-1" @click="emit('open', a)">
              <span class="w-1 self-stretch rounded-full" :class="deptColor(a.department).dot" />
              <span class="min-w-0 flex-1">
                <span class="block text-sm font-semibold text-gray-900"><DeptBadge :department="a.department" class="mr-1.5" />{{ a.title }}
                  <EventTag :activity="a" class="ml-1.5" /><TentativeTag v-if="!planner" :activity="a" class="ml-1" />
                  <span v-if="a.status === 'Cancelled' || a.status === 'Done'" class="ml-1 text-[10px] font-bold uppercase text-gray-400">{{ a.status }}</span>
                </span>
                <span class="block text-xs text-gray-500">{{ fmtRange(a) }} · {{ a.department }}<template v-if="a.venue || a.location_details"> · {{ a.venue || a.location_details }}</template></span>
                <span v-if="a.service_relation === REPLACES" class="block text-[11px] text-indigo-700">Replaces the worship service{{ signedIn ? ` · pastor: ${a.pastor_approval || "not asked"}` : "" }}</span>
                <span v-else-if="a.service_relation === PART_OF_SERVICE" class="block text-[11px] text-gray-500">During the worship service</span>
                <span v-for="(c, i) in a.conflicts || []" :key="i" class="block text-[11px] text-red-600">⚠ {{ c.message }}</span>
                <MarkdownView v-if="a.details" :text="a.details" compact class="mt-1" />
              </span>
              <span v-if="signedIn && a.sponsored" class="text-[11px] font-semibold text-amber-700 shrink-0" :title="a.sponsored_by ? `Sponsored by ${a.sponsored_by}` : 'Sponsored'">Sponsored</span>
              <span v-else-if="signedIn && a.budget" class="text-xs font-semibold text-gray-600 tabular shrink-0">₱{{ Number(a.budget).toLocaleString() }}</span>
            </button>
          </li>
        </ul>
      </div>
    </div>
  </section>
</template>
