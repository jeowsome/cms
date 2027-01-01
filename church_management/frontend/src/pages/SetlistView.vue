<script setup>
/**
 * A service's setlist in practice mode: step through the songs, each opening
 * in the key the worship leader set. /music/setlist/:name for the team,
 * /shared/setlist/:token for the public link.
 */
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { useSongsStore } from "@/stores/songs";
import SongPractice from "@/components/songs/SongPractice.vue";

const props = defineProps({ publicView: { type: Boolean, default: false } });
const LOGO = "/assets/church_management/images/jbc-logo-192.png";

const route = useRoute();
const router = useRouter();
const store = useSongsStore();

const setlist = ref(null);
const error = ref("");
const listOpen = ref(false);

async function load() {
  error.value = "";
  setlist.value = null;
  try {
    setlist.value = props.publicView
      ? await call(store.API + "get_shared_setlist", { token: route.params.token })
      : await call(store.API + "get_setlist", { name: route.params.name });
  } catch (e) {
    error.value = props.publicView ? "This setlist link is no longer shared." : e.message || "Could not load this setlist.";
  }
}
watch(() => [route.params.name, route.params.token], load, { immediate: true });

const index = computed(() => {
  const n = setlist.value?.items.length || 0;
  const i = parseInt(route.query.i, 10) || 0;
  return Math.min(Math.max(i, 0), Math.max(n - 1, 0));
});
const current = computed(() => setlist.value?.items[index.value] || null);

function go(i) {
  listOpen.value = false;
  router.replace({ query: { ...route.query, i } });
}

const dateLabel = computed(() =>
  setlist.value
    ? new Date(setlist.value.service_date + "T00:00:00").toLocaleDateString("en-US", { weekday: "short", month: "long", day: "numeric" }) +
      (setlist.value.service_time ? ` · ${setlist.value.service_time}` : "")
    : ""
);

function back() {
  if (window.history.state?.back) router.back();
  else router.push("/music/songs");
}
</script>

<template>
  <div v-if="error" class="min-h-[100dvh] flex flex-col items-center justify-center gap-3 px-6 text-center">
    <div class="text-4xl">🎵</div>
    <p class="text-sm text-ink-600">{{ error }}</p>
  </div>
  <div v-else-if="!setlist" class="min-h-[100dvh] flex items-center justify-center text-sm text-ink-400">Loading setlist…</div>
  <div v-else-if="!current" class="min-h-[100dvh] flex flex-col items-center justify-center gap-3 px-6 text-center">
    <p class="text-sm text-ink-600">No songs in this setlist yet.</p>
    <button v-if="!publicView" class="text-sm font-bold text-rose-700 hover:underline" @click="back">Back</button>
  </div>

  <SongPractice v-else :song="current" :start-key="current.setlist_key" :setlist-notes="current.setlist_notes">
    <template #top="{ dark }">
      <div class="shrink-0 px-3 py-2 flex items-center gap-2 relative" :class="dark ? 'bg-black text-ink-200' : 'bg-gradient-to-r from-rose-700 to-rose-800 text-white'">
        <button v-if="!publicView" class="h-8 w-8 rounded-lg hover:bg-white/10 flex items-center justify-center" aria-label="Back" @click="back">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path stroke-linecap="round" stroke-linejoin="round" d="m15 18-6-6 6-6"/></svg>
        </button>
        <img v-else :src="LOGO" alt="" class="w-6 h-6 rounded-full ml-1" />
        <div class="min-w-0 flex-1">
          <div class="text-[10px] font-black uppercase tracking-widest opacity-80 truncate">Setlist · {{ dateLabel }}<template v-if="setlist.title"> · {{ setlist.title }}</template></div>
        </div>
        <button class="h-8 px-3 rounded-lg bg-white/15 hover:bg-white/25 text-xs font-bold whitespace-nowrap" :aria-expanded="listOpen" @click="listOpen = !listOpen">
          {{ index + 1 }} / {{ setlist.items.length }} ▾
        </button>

        <div v-if="listOpen" class="absolute right-2 top-full mt-1 z-40 w-72 max-w-[calc(100vw-1rem)] rounded-xl shadow-2xl ring-1 overflow-hidden"
             :class="dark ? 'bg-ink-800 ring-ink-700' : 'bg-white ring-ink-200'">
          <button
            v-for="(it, i) in setlist.items" :key="i"
            class="w-full px-4 py-2.5 flex items-center gap-3 text-left"
            :class="[i === index ? (dark ? 'bg-ink-700' : 'bg-rose-50') : '', dark ? 'hover:bg-ink-700 text-ink-100' : 'hover:bg-rose-50 text-ink-900']"
            @click="go(i)"
          >
            <span class="text-[10px] font-black w-4 opacity-60">{{ i + 1 }}</span>
            <span class="flex-1 min-w-0">
              <span v-if="it.setlist_section" class="block text-[9px] font-black uppercase tracking-widest opacity-60">{{ it.setlist_section }}</span>
              <span class="block text-sm font-semibold truncate">{{ it.title }}</span>
            </span>
            <span class="text-[11px] font-bold" :class="dark ? 'text-amber-300' : 'text-rose-700'">{{ it.setlist_key || it.song_key }}</span>
          </button>
        </div>
      </div>
    </template>

    <template #bottom="{ dark }">
      <div class="shrink-0 border-t px-3 py-2 flex items-center gap-2"
           :class="dark ? 'bg-ink-900 border-ink-800' : 'bg-white border-ink-100'"
           style="padding-bottom: max(0.5rem, env(safe-area-inset-bottom))">
        <button
          class="flex-1 min-w-0 h-11 px-3 rounded-xl text-left disabled:opacity-30"
          :class="dark ? 'bg-ink-800 text-ink-100' : 'bg-ink-50 text-ink-800'"
          :disabled="index === 0"
          @click="go(index - 1)"
        >
          <div class="text-[9px] font-black uppercase tracking-widest opacity-60">‹ Previous</div>
          <div class="text-xs font-bold truncate">{{ setlist.items[index - 1]?.title || "—" }}</div>
        </button>
        <button
          class="flex-1 min-w-0 h-11 px-3 rounded-xl text-right disabled:opacity-30"
          :class="dark ? 'bg-rose-700 text-white' : 'bg-rose-600 text-white'"
          :disabled="index >= setlist.items.length - 1"
          @click="go(index + 1)"
        >
          <div class="text-[9px] font-black uppercase tracking-widest opacity-80">Next ›</div>
          <div class="text-xs font-bold truncate">{{ setlist.items[index + 1]?.title || "End of setlist" }}</div>
        </button>
      </div>
    </template>
  </SongPractice>
</template>
