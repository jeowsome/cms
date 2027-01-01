<script setup>
import { onBeforeUnmount, ref } from "vue";

/** The calendar's outline while its events load, in the shape of the view
 * that is coming, with a line saying what is going on. */
const props = defineProps({
  view: { type: String, default: "month" }, // month | year | list
  year: { type: Number, required: true },
});
const message = ref(`Getting the ${props.year} calendar ready…`);
const timers = [
  setTimeout(() => (message.value = "Gathering events from every department…"), 2500),
  setTimeout(() => (message.value = "This is taking longer than usual. Still working on it…"), 8000),
];
onBeforeUnmount(() => timers.forEach(clearTimeout));

// Uneven on purpose, like a real month.
const chips = (i) => [0, 2, 0, 1, 0, 0, 1, 3, 0, 0, 1, 0, 0, 2][(i * 5) % 14];
</script>

<template>
  <div aria-busy="true">
    <div aria-hidden="true" class="skeleton-in">
      <div v-if="view === 'month'" class="bg-white rounded-2xl border border-gray-200 overflow-hidden">
        <div class="h-8 bg-gray-50 border-b border-gray-200" />
        <div class="grid grid-cols-7">
          <div v-for="i in 35" :key="i" class="min-h-[4.5rem] sm:min-h-[7.5rem] border-b border-r border-gray-100 p-1.5 sm:p-2 space-y-1.5">
            <div class="shimmer h-4 w-4 rounded-full" />
            <div v-for="n in chips(i)" :key="n" class="shimmer h-2 sm:h-4 rounded" :style="{ width: `${95 - ((i * n * 7) % 35)}%` }" />
          </div>
        </div>
      </div>
      <div v-else-if="view === 'year'" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div v-for="i in 12" :key="i" class="bg-white rounded-2xl border border-gray-200 p-3">
          <div class="shimmer h-4 w-20 rounded mb-4" />
          <div class="grid grid-cols-7 gap-x-3 gap-y-5"><div v-for="d in 35" :key="d" class="shimmer h-4 rounded" /></div>
        </div>
      </div>
      <div v-else class="space-y-2">
        <div class="shimmer h-4 w-32 rounded mb-3" />
        <div v-for="i in 6" :key="i" class="flex bg-white rounded-2xl border border-gray-200 overflow-hidden">
          <div class="w-20 shrink-0 bg-gray-50 border-r border-gray-100 p-3 flex flex-col items-center gap-2"><div class="shimmer h-3 w-8 rounded" /><div class="shimmer h-7 w-9 rounded" /></div>
          <div class="flex-1 p-4 space-y-3"><div v-for="n in 1 + (i % 3)" :key="n" class="shimmer h-4 rounded" :style="{ width: `${70 - ((i * n * 11) % 35)}%` }" /></div>
        </div>
      </div>
    </div>
    <p role="status" class="mt-4 text-center text-sm text-gray-500"><Transition name="soft" mode="out-in"><span :key="message" class="inline-block">{{ message }}</span></Transition></p>
  </div>
</template>
