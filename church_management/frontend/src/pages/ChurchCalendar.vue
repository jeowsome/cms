<script setup>
import { computed, defineAsyncComponent, nextTick, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import { usePersistedRef } from "@/composables/usePersistedRef";
import AppButton from "@/components/AppButton.vue";
import DeptBadge from "@/components/DeptBadge.vue";
import EventTag from "@/components/EventTag.vue";
import ActivityModal from "@/components/ActivityModal.vue";
import TentativeTag from "@/components/TentativeTag.vue";
import MarkdownView from "@/components/MarkdownView.vue";
import ToggleSwitch from "@/components/ToggleSwitch.vue";
import CalendarSkeleton from "@/components/calendar/CalendarSkeleton.vue";
import DayPane from "@/components/calendar/DayPane.vue";
import MoreMenu from "@/components/calendar/MoreMenu.vue";
import NavStepper from "@/components/calendar/NavStepper.vue";
import PickMenu from "@/components/calendar/PickMenu.vue";
import PublicHeader from "@/components/calendar/PublicHeader.vue";
import { calendarYear } from "@/composables/useCalendarYear";
import { useDaySelection } from "@/composables/useDaySelection";
import { useSessionStore } from "@/stores/session";
import { setYearPublished } from "@/utils/publishYear";
import { DropdownMenuContent, DropdownMenuItem, DropdownMenuPortal, DropdownMenuRoot, DropdownMenuTrigger } from "reka-ui";
import { useEventListener } from "@vueuse/core";
import {
  MONTHS, REPLACES, WEEKDAYS, byDay, deptColor, deptShort, fmtDate, fmtRange, fmtRuns, fmtTime,
  monthGrid, parseIso, servicesOn, todayIso,
} from "@/utils/calendar";
const RegularActivityForm = defineAsyncComponent(() => import("@/components/gpoa/RegularActivityForm.vue"));

/**
 * The church calendar. `publicView` is the page for everyone (no login):
 * the published years' public activities, high-level details only. Every
 * signed-in account reads the published years in full; planners also see
 * unpublished years and conflicts; only the Administrator makes changes.
 */
const props = defineProps({ publicView: { type: Boolean, default: false } });
const router = useRouter();
const route = useRoute();
const session = useSessionStore();

const now = new Date();
// Kept for the browser tab, so a refresh stays on the month being planned.
const stateKey = props.publicView ? "cm-cal-public" : "cm-cal";
const year = props.publicView ? usePersistedRef(`${stateKey}-year`, now.getFullYear(), "session") : calendarYear;
const month = usePersistedRef(`${stateKey}-month`, now.getMonth(), "session");
const view = props.publicView ? usePersistedRef("cm-cal-view-public", "list") : usePersistedRef("cm-cal-view", "month");
const showProposed = usePersistedRef("cm-cal-proposed", true);
// The public page starts without holidays; planners keep their own switch.
const showHolidays = props.publicView ? usePersistedRef("cm-cal-holidays-public", false) : usePersistedRef("cm-cal-holidays", true);
const departments = usePersistedRef(`${stateKey}-departments`, []); // shown ones; none ticked = all

/** Open a year at today, or at January when it isn't this year. */
function goToYear(y) {
  year.value = y;
  month.value = y === now.getFullYear() ? now.getMonth() : 0;
}
// The home page links to a year: /calendar#/church-calendar?year=2027
const linkedYear = Number(route.query.year) || null;
if (linkedYear && linkedYear !== year.value) goToYear(linkedYear);
// "See the full calendar" on the home page asks for the list.
if (["month", "year", "list"].includes(route.query.view)) view.value = route.query.view;

const { data, isPending, error, refetch } = useQuery({
  key: () => ["church-calendar", year.value, props.publicView],
  query: () =>
    call("church_management.api.church_calendar.get_calendar", {
      from_date: `${year.value}-01-01`,
      to_date: `${year.value}-12-31`,
      include_proposed: 1, // the Proposed switch hides them here, not on the server
      public: props.publicView ? 1 : 0,
    }),
});
const planner = computed(() => !!data.value?.planner);
const signedIn = computed(() => !!data.value?.signed_in);
const canEdit = computed(() => !!data.value?.can_edit);
const yearPublished = computed(() => (data.value?.published_years || []).includes(year.value));
// First visit without a year: open the nearest published one, so the page
// isn't empty when only next year is out.
if (props.publicView && !linkedYear) {
  const stop = watch(data, (d) => {
    if (!d) return;
    const years = d.published_years || [];
    const next = years.find((y) => y >= now.getFullYear());
    if (year.value === now.getFullYear() && !years.includes(year.value) && next) goToYear(next);
    queueMicrotask(() => stop());
  }, { immediate: true });
}

const { data: options } = useQuery({
  key: ["planner-options"],
  query: () => call("church_management.api.church_calendar.get_planner_options"),
  enabled: () => planner.value,
});
const { data: pending, refetch: refetchPending } = useQuery({
  key: ["pending-approvals"],
  query: () => call("church_management.api.church_calendar.pending_approvals"),
  enabled: () => planner.value,
});

const inDepartment = (a) => !departments.value.length || departments.value.includes(a.department);
const activities = computed(() =>
  (data.value?.activities || []).filter((a) => inDepartment(a) && (!planner.value || showProposed.value || a.status !== "Proposed")));
const days = computed(() => byDay(activities.value));
/** ISO date → Philippine holiday name, while the Holidays toggle is on. */
const holidays = computed(() =>
  showHolidays.value ? Object.fromEntries((data.value?.holidays || []).map((h) => [h.date, h.name])) : {});
// Tentative: planned for the year, no date yet. Always listed, whatever the Proposed switch says.
const undated = computed(() => (data.value?.undated || []).filter(inDepartment));
const undatedOpen = usePersistedRef(`${stateKey}-undated`, props.publicView);

const VIEWS = [{ value: "month", label: "Month" }, { value: "year", label: "Year" }, { value: "list", label: "List" }];
const departmentOptions = computed(() =>
  // Ticked departments stay listed in a year they have nothing in, so they can be unticked.
  [...new Set([...(data.value?.activities || []), ...(data.value?.undated || [])].map((a) => a.department).concat(departments.value))]
    .sort()
    .map((d) => ({ value: d, label: d, dot: deptColor(d).dot })));
const departmentText = computed(() => {
  const n = departments.value.length;
  if (!n) return "All departments";
  return n <= 2 ? departments.value.map(deptShort).sort().join(", ") : `${n} departments`;
});

// ---------- navigation: ‹ month › and ‹ year ›
function stepYear(n) {
  year.value += n;
}
function stepMonth(n) {
  if (view.value === "list") {
    // The list holds the whole year: go to the previous or next month in it.
    const to = listMonths.value[listIndex.value + n];
    if (to) scrollToMonth(to.m);
    return;
  }
  const m = month.value + n;
  month.value = (m + 12) % 12;
  if (m < 0) year.value--;
  if (m > 11) year.value++;
}
async function goToday() {
  year.value = now.getFullYear();
  month.value = now.getMonth();
  if (view.value === "list" && !isPending.value) {
    await nextTick();
    scrollToMonth(nearestMonth());
  }
}

const grid = computed(() => monthGrid(year.value, month.value));
const yearGrids = computed(() => MONTHS.map((name, m) => ({ name, m, cells: monthGrid(year.value, m) })));

/** List view: the year's days that have events, grouped by month, each day
 * with its worship services and its events (multi-day events on each day). */
const listMonths = computed(() => {
  const byMonth = {};
  const dates = [...new Set([...Object.keys(days.value), ...Object.keys(holidays.value)])].sort();
  for (const date of dates) {
    if (!date.startsWith(`${year.value}-`)) continue;
    const items = [...(days.value[date] || [])].sort((a, b) =>
      (a.all_day || !a.start_time ? "" : a.start_time).localeCompare(b.all_day || !b.start_time ? "" : b.start_time) || a.title.localeCompare(b.title));
    (byMonth[Number(date.slice(5, 7)) - 1] ||= []).push({ date, items, services: servicesFor(date), holiday: holidays.value[date] });
  }
  return Object.keys(byMonth).map(Number).sort((x, y) => x - y).map((m) => ({
    m,
    name: MONTHS[m],
    days: byMonth[m],
    count: new Set(byMonth[m].flatMap((d) => d.items.map((a) => a.name))).size,
  }));
});

// ---------- list view: the month on screen, and jumping between months
const root = ref(null);
const bar = ref(null); // stays on top while the list scrolls
const STRIP = 48; // what PublicHeader leaves on top of it (the bar's top-12)
const listIndex = computed(() => listMonths.value.findIndex((x) => x.m === month.value));
const scroller = () => (props.publicView ? root.value : document.getElementById("main-scroll-area"));
const sectionOf = (m) => root.value?.querySelector(`[data-month="${m}"]`);
/** The shown month, or the closest later (else earlier) one that has entries. */
function nearestMonth() {
  const ms = listMonths.value.map((x) => x.m);
  return ms.find((m) => m >= month.value) ?? ms[ms.length - 1];
}
// After a jump the label stays on that month (a short last month can't reach
// the top) until the person scrolls.
let follow = true;
function scrollToMonth(m) {
  const el = sectionOf(m);
  if (!el) return;
  follow = false;
  month.value = m;
  const box = scroller();
  if (props.publicView && m === listMonths.value[0].m) {
    box.scrollTop = 0; // nothing comes before it: show the whole page header
    return;
  }
  const strip = props.publicView ? STRIP : 0;
  box.scrollTop += el.getBoundingClientRect().top - bar.value.getBoundingClientRect().height - strip - box.getBoundingClientRect().top - 12;
}
for (const ev of ["wheel", "touchmove", "pointerdown", "keydown"]) useEventListener(window, ev, () => (follow = true), { passive: true, capture: true });
useEventListener(window, "scroll", () => {
  if (view.value !== "list" || !follow) return;
  const line = bar.value?.getBoundingClientRect().bottom + 40;
  const seen = listMonths.value.filter((x) => sectionOf(x.m)?.getBoundingClientRect().top <= line);
  const first = seen.length ? seen[seen.length - 1] : listMonths.value[0];
  if (first) month.value = first.m;
}, { passive: true, capture: true });
watch(() => (view.value === "list" && !isPending.value ? year.value : null), async (y) => {
  if (y === null) return;
  await nextTick();
  scrollToMonth(nearestMonth());
}, { immediate: true, flush: "post" });

function servicesFor(date) {
  return servicesOn(date, data.value?.services, data.value?.replaced);
}
function chipClass(a) {
  const c = deptColor(a.department);
  return [
    c.chip,
    "ring-1",
    a.status === "Proposed" ? "border border-dashed border-gray-400" : "",
    a.status === "Cancelled" ? "line-through opacity-60" : "",
    a.status === "Done" ? "opacity-70" : "",
    a.conflicts?.length ? "!ring-2 !ring-red-500" : "",
  ];
}

// ---------- editing
const modal = ref({ open: false, activity: null, defaults: {} });
const detail = ref(null);
/** A new event on the given days; none: the date is chosen in the form. */
function openNew(dates) {
  if (!canEdit.value) return;
  modal.value = { open: true, activity: null, defaults: { dates, start_date: dates[0] || "", year: year.value } };
}
function openUndated() {
  modal.value = { open: true, activity: null, defaults: { no_date: true, year: year.value } };
}
function openActivity(a, defaults = {}) {
  if (!planner.value) {
    detail.value = a;
    return;
  }
  modal.value = { open: true, activity: a, defaults };
}
function onSaved() {
  modal.value.open = false;
  picked.clear();
  refetch();
  refetchPending();
}

// ---------- "+ Activity": a one-time event, or a regular (repeating) one
const regular = ref(null); // { year, defaults } while the regular form is open
const regularResult = ref(null);
function openRegular(date) {
  const d = parseIso(date);
  const y = d.getFullYear();
  if (!(data.value?.gpoa_years || []).includes(y)) {
    if (confirm(`There is no GPOA ${y} yet. Regular activities belong to a year's GPOA. Open GPOA ${y} to start it?`)) router.push(`/gpoa/${y}`);
    return;
  }
  const lastWeek = d.getDate() + 7 > new Date(y, d.getMonth() + 1, 0).getDate();
  const nth = Math.ceil(d.getDate() / 7);
  regular.value = {
    year: y,
    defaults: {
      weekday: WEEKDAYS[d.getDay()],
      weeks_of_month: nth === 5 || (lastWeek && nth > 4) ? "last" : String(nth),
      start_month: d.getMonth() + 1,
    },
  };
}
function onRegularSaved(res) {
  regular.value = null;
  regularResult.value = { ...res.sync, title: res.row.description, label: res.row.repeat_label };
  refetch();
}

// ---------- picked days (shown in the pane at the bottom)
const paneMinimized = usePersistedRef("cm-cal-pane-minimized", false);
const picked = useDaySelection({
  multi: () => canEdit.value,
  isBusy: () => modal.value.open || !!detail.value || !!regular.value,
});
const { selected, picking } = picked;
const pickedDays = computed(() =>
  selected.value.map((date) => ({ date, items: days.value[date] || [], services: servicesFor(date), holiday: holidays.value[date] })));
/** Where a regular activity starts when no day is picked: the month on screen. */
const anchorDay = computed(() => {
  if (selected.value.length) return selected.value[0];
  const first = `${year.value}-${String(month.value + 1).padStart(2, "0")}-01`;
  return todayIso().startsWith(first.slice(0, 7)) ? todayIso() : first;
});

// ---------- publishing one year
const canPublish = computed(() => planner.value && session.isPlanningAdmin && (data.value?.gpoa_years || []).includes(year.value));
const publishing = ref(false);
async function publish(on) {
  publishing.value = true;
  try {
    const gpoa = await call("church_management.api.gpoa.get_gpoa", { year: year.value });
    if (await setYearPublished(gpoa, on)) await refetch();
  } catch (e) {
    alert(e.message);
  } finally {
    publishing.value = false;
  }
}

const sundayTimes = computed(() => {
  const times = (data.value?.services || []).filter((s) => s.weekday === "Sunday").map((s) => fmtTime(s.start_time));
  return times.length ? `Sunday worship ${times.join(", ").replace(/, ([^,]*)$/, " and $1")}` : "";
});

watch(view, (v) => {
  // From the year view, open the month of the picked day.
  if (v === "month" && selected.value.length) month.value = Number(selected.value[0].slice(5, 7)) - 1;
});
function openMonth(m) {
  month.value = m;
  view.value = "month";
}
</script>

<template>
  <!-- h-full, not h-screen: on phones 100vh is taller than the screen, and the page would scroll twice. -->
  <div ref="root" :tabindex="publicView ? -1 : null" :class="publicView ? 'h-full overflow-y-auto bg-slate-50 outline-none' : ''">
    <PublicHeader v-if="publicView" :year="year" :times="sundayTimes" :scroller="root" />

    <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-6xl mx-auto w-full">
      <!-- Public page: everything in one row, on top while the page scrolls. Phones get the rest in a menu. -->
      <div v-if="publicView" ref="bar" class="sticky top-12 z-30 -mt-4 sm:-mt-6 mb-2 -mx-4 sm:-mx-6 px-3 sm:px-6 py-2.5 flex items-center justify-between sm:justify-start gap-1 min-[350px]:gap-1.5 sm:gap-2 bg-slate-50">
        <NavStepper v-if="view !== 'year'" compact :label="MONTHS[month]" unit="month" width="w-8 min-[350px]:w-9 md:w-[5.5rem]"
                    :prev-disabled="view === 'list' && listIndex <= 0" :next-disabled="view === 'list' && listIndex >= listMonths.length - 1" @step="stepMonth" />
        <NavStepper compact :label="year" unit="year" width="w-8 min-[350px]:w-9 md:w-12" @step="stepYear" />
        <AppButton size="sm" variant="secondary" class="!hidden md:!inline-flex h-9 shrink-0" @click="goToday">Today</AppButton>
        <div class="flex min-w-0 min-[350px]:shrink-0"><PickMenu v-model="view" :options="VIEWS" label="View" :text="VIEWS.find((v) => v.value === view)?.label" suffix="view" /></div>
        <div class="hidden md:flex min-w-0 items-center gap-3">
          <PickMenu v-model="departments" multiple :options="departmentOptions" label="Departments" :text="departmentText" all-label="All departments" />
          <ToggleSwitch v-model="showHolidays" label="Holidays" class="shrink-0" />
        </div>
        <div class="md:hidden"><MoreMenu v-model:departments="departments" v-model:holidays="showHolidays" :options="departmentOptions" @today="goToday" /></div>
      </div>

      <template v-else>
      <!-- Where we are, and the main actions. Stays on top while the list scrolls. -->
      <div ref="bar" class="flex flex-wrap items-center gap-2 pb-2" :class="view === 'list' ? 'sticky top-0 z-30 -mx-4 sm:-mx-6 px-4 sm:px-6 pt-2 bg-gray-50' : ''">
        <h1 class="hidden xl:block text-2xl font-bold text-gray-900 mr-2">Calendar</h1>
        <NavStepper v-if="view !== 'year'" :label="MONTHS[month]" unit="month" width="min-w-[5rem] sm:min-w-[5.5rem]"
                    :prev-disabled="view === 'list' && listIndex <= 0" :next-disabled="view === 'list' && listIndex >= listMonths.length - 1" @step="stepMonth" />
        <NavStepper :label="year" unit="year" @step="stepYear" />
        <AppButton size="sm" variant="secondary" class="h-9" @click="goToday">Today</AppButton>

        <div v-if="canPublish || canEdit" class="flex items-center gap-2 sm:ml-auto" data-keep-days>
          <template v-if="canPublish">
            <AppButton v-if="!yearPublished" variant="secondary" class="h-10" :loading="publishing" :title="`Only planners see the ${year} activities until you publish them`" @click="publish(true)">Publish {{ year }}</AppButton>
            <DropdownMenuRoot v-else :modal="false">
              <DropdownMenuTrigger as-child><AppButton variant="secondary" class="h-10 !text-emerald-700" :loading="publishing">✓ {{ year }} published ▾</AppButton></DropdownMenuTrigger>
              <DropdownMenuPortal>
                <DropdownMenuContent align="end" :side-offset="4" class="z-[55] w-56 rounded-xl bg-white p-1 shadow-xl ring-1 ring-gray-200 text-sm text-gray-800">
                  <DropdownMenuItem as-child class="block w-full text-left px-3 py-2 rounded-lg outline-none cursor-pointer data-[highlighted]:bg-gray-100"><a :href="`/calendar#/church-calendar?year=${year}`" target="_blank" rel="noopener">Open the public page ↗</a></DropdownMenuItem>
                  <DropdownMenuItem class="block w-full text-left px-3 py-2 rounded-lg outline-none cursor-pointer data-[highlighted]:bg-gray-100" @select="publish(false)">Unpublish {{ year }}</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenuPortal>
            </DropdownMenuRoot>
          </template>
          <DropdownMenuRoot v-if="canEdit" :modal="false">
            <DropdownMenuTrigger as-child><AppButton class="h-10">+ Activity ▾</AppButton></DropdownMenuTrigger>
            <DropdownMenuPortal>
              <DropdownMenuContent align="end" :side-offset="4" class="z-[55] w-72 rounded-xl bg-white p-1 shadow-xl ring-1 ring-gray-200">
                <DropdownMenuItem class="block w-full text-left px-3 py-2 rounded-lg outline-none cursor-pointer data-[highlighted]:bg-gray-100" @select="openNew(selected)">
                  <span class="block text-sm font-semibold text-gray-900">One-time event</span>
                  <span class="block text-xs text-gray-500">{{ selected.length ? `On ${fmtRuns(selected)}` : "Choose the date in the form, or pick days on the calendar first" }}</span>
                </DropdownMenuItem>
                <DropdownMenuItem class="block w-full text-left px-3 py-2 rounded-lg outline-none cursor-pointer data-[highlighted]:bg-gray-100" @select="openUndated">
                  <span class="block text-sm font-semibold text-gray-900">Event with no date yet</span>
                  <span class="block text-xs text-gray-500">Tentative, planned for {{ year }}. Set the date later</span>
                </DropdownMenuItem>
                <DropdownMenuItem class="block w-full text-left px-3 py-2 rounded-lg outline-none cursor-pointer data-[highlighted]:bg-gray-100" @select="openRegular(anchorDay)">
                  <span class="block text-sm font-semibold text-gray-900">Regular activity ↻</span>
                  <span class="block text-xs text-gray-500">Repeats weekly, monthly, quarterly… with a budget each time</span>
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenuPortal>
          </DropdownMenuRoot>
        </div>
      </div>

      <!-- What is shown -->
      <div class="flex flex-wrap items-center gap-x-2 sm:gap-x-3 gap-y-1 mb-4">
        <PickMenu v-model="view" :options="VIEWS" label="View" :text="`${VIEWS.find((v) => v.value === view)?.label} view`" />
        <PickMenu v-model="departments" multiple :options="departmentOptions" label="Departments" :text="departmentText" all-label="All departments" />
        <ToggleSwitch v-if="planner" v-model="showProposed" label="Proposed" />
        <ToggleSwitch v-model="showHolidays" label="Holidays" />
        <button v-if="signedIn" type="button" :aria-expanded="undatedOpen" @click="undatedOpen = !undatedOpen"
                class="inline-flex items-center gap-1.5 h-9 px-3 rounded-xl border border-dashed text-xs font-semibold focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                :class="undatedOpen ? 'border-brand-400 bg-brand-50 text-brand-800' : 'border-gray-400 bg-white text-gray-700 hover:bg-gray-50'">
          No date yet
          <span class="min-w-[1.25rem] px-1 rounded-full text-center leading-5" :class="undated.length ? 'bg-amber-100 text-amber-900' : 'bg-gray-100 text-gray-500'">{{ undated.length }}</span>
        </button>
      </div>
      </template>

      <!-- Publish state -->
      <div v-if="data && !yearPublished && !planner" class="mb-4 p-3 rounded-2xl bg-amber-50 border border-amber-100 text-sm text-amber-900">
        The {{ year }} church events haven't been published yet. Worship services are shown; activities appear once the church publishes them.
      </div>

      <div v-if="regularResult" class="mb-4 p-3 rounded-2xl text-xs" :class="regularResult.skipped.length ? 'bg-amber-50 text-amber-900' : 'bg-emerald-50 text-emerald-900'" role="status">
        <div class="flex justify-between gap-2">
          <p class="font-bold">“{{ regularResult.title }}” ({{ regularResult.label }}): {{ regularResult.created }} dates added<template v-if="regularResult.updated">, {{ regularResult.updated }} updated</template><template v-if="regularResult.skipped.length">, {{ regularResult.skipped.length }} skipped because of conflicts</template>.</p>
          <button class="font-bold" aria-label="Dismiss" @click="regularResult = null">✕</button>
        </div>
        <ul v-if="regularResult.skipped.length" class="mt-1 space-y-0.5 max-h-24 overflow-y-auto">
          <li v-for="(x, i) in regularResult.skipped" :key="i">{{ fmtDate(x.date) }} — {{ x.reason }}</li>
        </ul>
        <router-link :to="`/gpoa/regular/${year}`" class="inline-block mt-1 font-semibold underline">See all regular activities</router-link>
      </div>

      <!-- Pastor approvals -->
      <div v-if="planner && pending?.length" class="mb-4 p-3 rounded-2xl bg-indigo-50 border border-indigo-100">
        <p class="text-xs font-bold text-indigo-900 mb-2">
          {{ pending.length }} {{ pending.length === 1 ? "activity asks" : "activities ask" }} to replace a worship service{{ options?.is_pastor ? " — your decision is needed" : " — waiting for the pastor" }}
        </p>
        <div class="flex flex-wrap gap-2">
          <button v-for="a in pending" :key="a.name" class="px-2.5 py-1 rounded-lg bg-white ring-1 ring-indigo-200 text-xs text-indigo-900 hover:bg-indigo-100" @click="openActivity(a)">
            {{ fmtDate(a.start_date) }} · {{ a.title }} <span class="text-indigo-500">({{ deptShort(a.department) }})</span>
          </button>
        </div>
      </div>

      <!-- Planned for the year, no date yet: never shown to the public -->
      <Transition name="soft"><section v-if="signedIn && undatedOpen" class="mb-4 rounded-2xl bg-white border border-dashed border-gray-300" aria-label="No date yet">
        <div class="flex items-center justify-between gap-2 px-4 pt-3 pb-1">
          <h2 class="text-sm font-bold text-gray-900">Planned for {{ year }}, no date yet</h2>
          <AppButton v-if="canEdit" size="sm" variant="secondary" @click="openUndated">+ Add</AppButton>
        </div>
        <p v-if="!undated.length" class="px-4 pb-3 text-sm text-gray-500">Every {{ year }} activity{{ departments.length ? " of these departments" : "" }} has a date.</p>
        <ul v-else class="px-2 pb-2 max-h-64 overflow-y-auto divide-y divide-gray-100">
          <li v-for="a in undated" :key="a.name" class="flex items-center gap-2 px-2">
            <button class="min-w-0 flex-1 text-left py-2 text-sm font-semibold text-gray-900 hover:underline" @click="openActivity(a)">
              <DeptBadge :department="a.department" class="mr-1.5" />{{ a.title }}<TentativeTag :activity="a" class="ml-1.5" />
              <span v-if="a.venue || a.location_details" class="ml-1.5 text-xs font-normal text-gray-500">{{ a.venue || a.location_details }}</span>
            </button>
            <AppButton v-if="canEdit" size="sm" variant="ghost" @click="openActivity(a, { set_date: true })">Set date</AppButton>
          </li>
        </ul>
      </section></Transition>

      <CalendarSkeleton v-if="isPending" :key="year" :view="view" :year="year" />
      <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>

      <!-- MONTH -->
      <template v-else-if="view === 'month'">
        <div class="view-in bg-white rounded-2xl border border-gray-200 overflow-hidden">
          <div class="grid grid-cols-7 bg-gray-50 border-b border-gray-200 text-[11px] font-bold text-gray-500 uppercase">
            <div v-for="d in ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']" :key="d" class="px-2 py-2 text-center">{{ d }}</div>
          </div>
          <div :key="`${year}-${month}`" class="view-in grid grid-cols-7 select-none" data-day-grid>
            <div v-for="c in grid" :key="c.date"
                 class="min-h-[4.5rem] sm:min-h-[7.5rem] border-b border-r border-gray-100 p-1 sm:p-1.5 cursor-pointer transition-colors"
                 :class="[c.inMonth ? 'bg-white hover:bg-gray-50' : 'bg-gray-50/60 text-gray-400', selected.includes(c.date) ? '!bg-brand-50 ring-2 ring-inset ring-brand-500' : '']"
                 @click="picked.click(c.date, $event)" @pointerdown="picked.down(c.date, $event)" @pointerenter="picked.enter(c.date)" @dblclick="openNew([c.date])">
              <div class="flex items-center justify-between">
                <button type="button" class="text-xs font-bold w-6 h-6 flex items-center justify-center rounded-full focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                        :aria-label="fmtDate(c.date, { weekday: 'long', month: 'long', day: 'numeric' })" :aria-pressed="selected.includes(c.date)"
                        :class="c.date === todayIso() ? 'bg-brand-600 text-white' : holidays[c.date] ? 'text-red-600' : ''">{{ c.day }}</button>
              </div>
              <p v-if="holidays[c.date]" class="hidden sm:block text-[10px] leading-4 font-semibold text-red-600 truncate" :title="holidays[c.date]">{{ holidays[c.date] }}</p>
              <!-- worship services -->
              <div class="hidden sm:block">
                <p v-for="s in servicesFor(c.date)" :key="s.name" class="text-[10px] leading-4 truncate" :class="s.replacedBy ? 'text-gray-300 line-through' : 'text-gray-400'">
                  ⛪ {{ fmtTime(s.start_time) }} {{ s.name.replace(' Worship', '') }}
                </p>
              </div>
              <!-- activities: chips on wide screens, dots on phones -->
              <div class="hidden sm:block space-y-0.5 mt-0.5">
                <button v-for="a in days[c.date] || []" :key="a.name"
                        class="w-full text-left px-1.5 py-0.5 rounded text-[11px] font-semibold truncate" :class="chipClass(a)"
                        :title="`${a.title} — ${a.department}`" @pointerdown.stop @dblclick.stop @click.stop="openActivity(a)">
                  <span v-if="a.conflicts?.length" aria-label="Has conflicts">⚠ </span><span class="mr-1 px-1 rounded bg-white/80 text-[9px] font-extrabold uppercase">{{ deptShort(a.department) }}</span>{{ !a.all_day && a.start_time && a.start_date === c.date ? fmtTime(a.start_time) + " " : "" }}{{ a.title }}
                </button>
              </div>
              <div class="sm:hidden flex flex-wrap gap-0.5 mt-1">
                <span v-for="a in days[c.date] || []" :key="a.name" class="w-1.5 h-1.5 rounded-full" :class="deptColor(a.department).dot" />
              </div>
            </div>
          </div>
        </div>
        <p class="text-[11px] text-gray-400 mt-2"><template v-if="canEdit"><span class="md:hidden">Tap a day, then “Pick more days” to choose several. </span><span class="hidden md:inline">Drag across days, or Ctrl/⌘-click them, then + Activity to add an event on those days. </span></template><template v-else>Click a day to see it. </template>Dashed outline = {{ planner ? "proposed, red ring = conflict" : "tentative, the date may still move" }}.</p>

      </template>

      <!-- YEAR -->
      <div v-else-if="view === 'year'" :key="`year-${year}`" class="view-in grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div v-for="g in yearGrids" :key="g.m" class="bg-white rounded-2xl border border-gray-200 p-3">
          <button class="text-sm font-bold text-gray-900 hover:text-brand-700 mb-2" @click="openMonth(g.m)">{{ g.name }}</button>
          <div class="grid grid-cols-7 text-[9px] text-gray-400 font-bold text-center mb-1">
            <span v-for="(d, i) in ['S', 'M', 'T', 'W', 'T', 'F', 'S']" :key="i">{{ d }}</span>
          </div>
          <div class="grid grid-cols-7 gap-y-0.5 select-none" data-day-grid>
            <button v-for="c in g.cells" :key="c.date" class="h-9 flex flex-col items-center justify-start rounded-md pt-0.5"
                    :class="[c.inMonth ? 'hover:bg-gray-100' : 'invisible', selected.includes(c.date) && c.inMonth ? 'bg-brand-50 ring-2 ring-inset ring-brand-500' : '']"
                    :title="[holidays[c.date], ...(days[c.date] || []).map((a) => `${a.title} (${deptShort(a.department)})`)].filter(Boolean).join('\n')"
                    :aria-pressed="selected.includes(c.date)"
                    @click="picked.click(c.date, $event)" @pointerdown="picked.down(c.date, $event)" @pointerenter="picked.enter(c.date)" @dblclick="openNew([c.date])">
              <span class="text-[11px] leading-4" :class="c.date === todayIso() ? 'font-bold text-brand-700' : holidays[c.date] ? 'font-semibold text-red-600' : 'text-gray-700'">{{ c.day }}</span>
              <span class="flex gap-px mt-0.5">
                <span v-for="a in (days[c.date] || []).slice(0, 4)" :key="a.name" class="w-1.5 h-1.5 rounded-full"
                      :class="[deptColor(a.department).dot, a.conflicts?.length ? 'ring-1 ring-red-500' : '', a.status === 'Proposed' ? 'opacity-50' : '']" />
              </span>
            </button>
          </div>
        </div>
      </div>

      <!-- LIST: one card per day that has events -->
      <div v-else class="space-y-6">
        <p v-if="!listMonths.length" class="text-sm text-gray-400">Nothing scheduled in {{ year }}.</p>
        <section v-for="m in listMonths" :key="m.name" :data-month="m.m">
          <h3 class="text-xs font-bold uppercase tracking-wide text-gray-500 mb-2">{{ m.name }} <span class="font-semibold normal-case tracking-normal text-gray-400">· {{ m.count }} {{ m.count === 1 ? "event" : "events" }}</span></h3>
          <div class="space-y-2">
            <div v-for="d in m.days" :key="d.date" class="bg-white rounded-2xl border overflow-hidden flex"
                 :class="d.date === todayIso() ? 'border-brand-300 ring-1 ring-brand-200' : 'border-gray-200'">
              <div class="w-16 sm:w-20 shrink-0 py-3 text-center border-r border-gray-100" :class="d.date === todayIso() ? 'bg-brand-50' : 'bg-gray-50'">
                <span class="block text-[10px] font-bold uppercase" :class="d.date === todayIso() ? 'text-brand-700' : 'text-gray-400'">{{ fmtDate(d.date, { weekday: "short" }) }}</span>
                <span class="block text-2xl font-bold text-gray-900 leading-7">{{ Number(d.date.slice(8)) }}</span>
                <span class="block text-[10px] font-semibold text-gray-400">{{ fmtDate(d.date, { month: "short" }) }}</span>
              </div>
              <div class="min-w-0 flex-1" :class="d.items.length ? '' : 'pb-2'">
                <p v-if="d.holiday" class="px-3 sm:px-4 pt-2 text-xs font-semibold text-red-600">🇵🇭 {{ d.holiday }}</p>
                <p v-if="d.services.length" class="px-3 sm:px-4 pt-2 text-[11px] text-gray-400 truncate">
                  <span v-for="(sv, i) in d.services" :key="sv.name" :class="sv.replacedBy ? 'line-through' : ''">{{ i ? " · " : "⛪ " }}{{ fmtTime(sv.start_time) }} {{ sv.name }}</span>
                </p>
                <ul class="divide-y divide-gray-100">
                  <li v-for="a in d.items" :key="a.name">
                    <button class="w-full text-left px-3 sm:px-4 py-2 flex items-start gap-3 hover:bg-gray-50" @click="openActivity(a)">
                      <span class="w-16 shrink-0 pt-0.5 text-xs font-semibold tabular text-gray-500" :class="publicView && !a.all_day && !a.start_time ? 'hidden sm:inline' : ''">
                        {{ a.all_day ? "All day" : a.start_time ? fmtTime(a.start_time) : "—" }}
                      </span>
                      <span class="min-w-0 flex-1">
                        <span class="block text-sm font-semibold text-gray-900" :class="a.status === 'Cancelled' ? 'line-through text-gray-400' : ''">
                          <DeptBadge :department="a.department" class="mr-1.5" />{{ a.title }}
                          <EventTag :activity="a" class="ml-1.5" /><TentativeTag v-if="!planner" :activity="a" class="ml-1" />
                          <span v-if="a.status === 'Cancelled' || a.status === 'Done'" class="ml-1 text-[10px] font-bold uppercase text-gray-400 no-underline">{{ a.status }}</span>
                        </span>
                        <span v-if="a.venue || a.location_details || (a.end_date && a.end_date !== a.start_date)" class="block text-xs text-gray-500">
                          <template v-if="a.end_date && a.end_date !== a.start_date">{{ fmtRange(a) }}<template v-if="a.venue || a.location_details"> · </template></template>{{ a.venue || a.location_details }}
                        </span>
                        <span v-for="(c, i) in a.conflicts || []" :key="i" class="block text-[11px] text-red-600">⚠ {{ c.message }}</span>
                      </span>
                      <span v-if="signedIn && a.sponsored" class="text-[11px] font-semibold text-amber-700 shrink-0" :title="a.sponsored_by ? `Sponsored by ${a.sponsored_by}` : 'Sponsored'">Sponsored</span>
                <span v-else-if="signedIn && a.budget" class="text-xs font-semibold text-gray-600 tabular shrink-0">₱{{ Number(a.budget).toLocaleString() }}</span>
                    </button>
                  </li>
                </ul>
              </div>
            </div>
          </div>
        </section>
      </div>

      <!-- The picked day or days -->
      <Transition name="pane"><DayPane v-if="selected.length && view !== 'list'" v-model:minimized="paneMinimized" v-model:picking="picking" data-keep-days
               class="bottom-[calc(0.5rem+env(safe-area-inset-bottom))]"
               :days="pickedDays" :planner="planner" :signed-in="signedIn" :can-edit="canEdit" @open="openActivity" @add="openNew(selected)" /></Transition>
    </div>

    <!-- Read-only detail: the public, and accounts that don't plan -->
    <Teleport to="body">
      <div v-if="detail" class="fixed inset-0 z-[60] flex items-end sm:items-center justify-center sm:p-4" @click.self="detail = null">
        <div class="absolute inset-0 bg-gray-900/40" @click="detail = null" />
        <div class="relative bg-white rounded-t-2xl sm:rounded-2xl shadow-2xl w-full max-w-md p-5 anim-pop max-h-[85dvh] overflow-y-auto">
          <span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-lg text-[11px] font-semibold ring-1" :class="deptColor(detail.department).chip">{{ detail.department }}</span>
          <EventTag :activity="detail" class="ml-1.5" /><TentativeTag :activity="detail" class="ml-1" />
          <h3 class="mt-2 text-lg font-bold text-gray-900">{{ detail.title }}</h3>
          <p class="text-sm text-gray-600 mt-1">{{ detail.start_date ? fmtRange(detail) : "No date yet" }}</p>
          <p v-if="detail.venue || detail.location_details" class="text-sm text-gray-600">{{ [detail.venue, detail.location_details].filter(Boolean).join(" · ") }}</p>
          <p v-if="detail.service_relation === REPLACES" class="text-sm text-indigo-700 mt-2">{{ (detail.pastor_approval ?? "Approved") === "Approved" ? "This replaces the regular worship service that day." : "Asks to replace the worship service that day; the pastor hasn't approved it." }}</p>
          <template v-if="signedIn">
            <MarkdownView v-if="detail.details" :text="detail.details" class="mt-3" />
            <dl class="mt-3 pt-3 border-t border-gray-100 grid grid-cols-[7rem_1fr] gap-y-1 text-sm">
              <dt class="text-gray-500">Budget</dt><dd class="text-gray-900 tabular">{{ detail.sponsored ? `Sponsored${detail.sponsored_by ? ` by ${detail.sponsored_by}` : ""}` : detail.budget ? `₱${Number(detail.budget).toLocaleString()}` : "Not set" }}</dd>
              <dt class="text-gray-500">Van needed</dt><dd class="text-gray-900">{{ detail.transport_needed ? "Yes" : "No" }}</dd>
              <template v-if="detail.headcount"><dt class="text-gray-500">Headcount</dt><dd class="text-gray-900">{{ detail.headcount }}</dd></template>
              <template v-if="detail.notes"><dt class="text-gray-500">Notes</dt><dd class="text-gray-900 whitespace-pre-line">{{ detail.notes }}</dd></template>
            </dl>
          </template>
          <div class="mt-4 text-right"><AppButton variant="secondary" @click="detail = null">Close</AppButton></div>
        </div>
      </div>
    </Teleport>

    <RegularActivityForm
      v-if="canEdit && regular"
      :year="regular.year"
      :defaults="regular.defaults"
      :departments="options?.departments ?? []"
      :venues="options?.venues || []"
      @close="regular = null"
      @saved="onRegularSaved"
    />

    <ActivityModal
      v-if="planner"
      :is-open="modal.open"
      :activity="modal.activity"
      :defaults="modal.defaults"
      :options="options || {}"
      @close="modal.open = false"
      @saved="onSaved"
      @partial="refetch"
      @deleted="onSaved"
    />
  </div>
</template>
