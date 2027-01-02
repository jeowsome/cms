<script setup>
/**
 * The public calendar's header. Scrolling tucks it up until a slim strip is
 * left, with the way home and back to the top. The sunbeams behind it are one
 * scene throughout: the dust drifts with the scroll, and a line of light along
 * the bottom edge shows how far down the page is.
 *
 * Kept apart from the page, so scrolling never re-renders the calendar itself.
 */
import { ref } from "vue";
import { useEventListener } from "@vueuse/core";
import SunLights from "@/components/SunLights.vue";

const props = defineProps({
  year: { type: Number, required: true },
  times: { type: String, default: "" },
  scroller: { type: Object, default: null }, // the element that scrolls
});
// Served by Frappe from the app's public folder, not bundled by Vite.
const LOGO = "/assets/church_management/images/jbc-logo-192.png";
const stuck = ref(false);
// Read by the scene on every frame; plain on purpose, nothing renders from it.
const light = { progress: 0, scrolled: 0 };

useEventListener(() => props.scroller, "scroll", () => {
  const el = props.scroller;
  light.scrolled = el.scrollTop;
  light.progress = el.scrollTop / Math.max(1, el.scrollHeight - el.clientHeight);
  stuck.value = el.scrollTop > 24;
}, { passive: true });

function toTop() {
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  props.scroller.focus({ preventScroll: true }); // this button is about to go away
  props.scroller.scrollTo({ top: 0, behavior: calm ? "auto" : "smooth" });
}
const LINK = "inline-flex items-center gap-1.5 h-9 px-3 rounded-full bg-white/10 ring-1 ring-white/20 text-xs font-semibold text-white hover:bg-white/20 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-yellow-300";
</script>

<template>
  <!-- Sticks with its last 3rem showing (the strip). -->
  <header class="sticky -top-11 sm:-top-9 z-40 h-[5.75rem] sm:h-[5.25rem] overflow-hidden bg-gradient-to-br from-emerald-900 to-emerald-950 text-white">
    <SunLights :light="light" />

    <div class="absolute inset-0 transition-opacity duration-200" :class="stuck ? 'opacity-0' : ''" :inert="stuck">
      <div class="h-full max-w-6xl mx-auto px-4 sm:px-6 flex items-center gap-3">
        <img :src="LOGO" alt="" class="w-11 h-11 shrink-0 rounded-full ring-4 ring-white/10" />
        <div class="min-w-0">
          <h1 class="text-lg sm:text-xl font-bold leading-tight">Church Events {{ year }}</h1>
          <p class="text-xs text-emerald-200">Jezreel Baptist Church Pasig<template v-if="times"><span class="hidden sm:inline"> · </span><span class="hidden sm:inline">{{ times }}</span><span class="block sm:hidden">{{ times.replace("Sunday worship", "Sundays") }}</span></template></p>
        </div>
        <a href="/" class="ml-auto shrink-0" :class="LINK">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m3 11 9-8 9 8M5.5 9.5V20h4.75v-5.5h3.5V20h4.75V9.5" /></svg>
          Home<span class="hidden sm:inline -ml-0.5">page</span>
        </a>
      </div>
    </div>

    <div class="absolute inset-x-0 bottom-0 h-12 transition duration-200" :class="stuck ? '' : 'opacity-0 translate-y-2'" :inert="!stuck">
      <div class="h-full max-w-6xl mx-auto px-3 sm:px-6 flex items-center justify-between gap-2">
        <a href="/" :class="LINK">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="m3 11 9-8 9 8M5.5 9.5V20h4.75v-5.5h3.5V20h4.75V9.5" /></svg>
          Home<span class="hidden sm:inline -ml-0.5">page</span>
        </a>
        <p class="min-w-0 truncate text-sm font-bold" aria-hidden="true"><span class="hidden sm:inline">Church </span>Events {{ year }}</p>
        <button type="button" :class="LINK" aria-label="Back to top" @click="toTop">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M12 19.5v-15m0 0-6.75 6.75M12 4.5l6.75 6.75" /></svg>
          <span class="hidden sm:inline">Back to top</span><span class="sm:hidden">Top</span>
        </button>
      </div>
    </div>
  </header>
</template>
