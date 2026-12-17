<script setup>
/**
 * One song in practice mode. Used for /music/songs/:name (music team) and
 * /shared/song/:token (public share link, read-only, no PDF).
 */
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { call } from "@/composables/useFrappeApi";
import { useSessionStore } from "@/stores/session";
import { useSongsStore } from "@/stores/songs";
import SongPractice from "@/components/songs/SongPractice.vue";
import ShareLink from "@/components/songs/ShareLink.vue";

const props = defineProps({ publicView: { type: Boolean, default: false } });
const LOGO = "/assets/church_management/images/jbc-logo-192.png";

const route = useRoute();
const router = useRouter();
const session = useSessionStore();
const store = useSongsStore();

const song = ref(null);
const error = ref("");
const shareOpen = ref(false);

async function load() {
  error.value = "";
  song.value = null;
  try {
    song.value = props.publicView
      ? await call(store.API + "get_shared_song", { token: route.params.token })
      : await call(store.API + "get_song", { name: route.params.name });
  } catch (e) {
    error.value = props.publicView
      ? "This song link is no longer shared."
      : e.message || "Could not load this song.";
  }
}
watch(() => [route.params.name, route.params.token], load, { immediate: true });

const canEdit = computed(() => !props.publicView && session.isWorshipLeader);

function back() {
  if (window.history.state?.back) router.back();
  else router.push("/music/songs");
}

const duplicating = ref(false);
async function duplicate() {
  duplicating.value = true;
  try {
    const name = await store.duplicate(song.value.name);
    router.push(`/music/songs/${encodeURIComponent(name)}/edit`);
  } catch (e) {
    window.alert(e.message || "Could not duplicate this song.");
  } finally {
    duplicating.value = false;
  }
}

async function setShare(enabled) {
  const r = await call(store.API + "set_song_share", { name: song.value.name, enabled: enabled ? 1 : 0 });
  song.value = { ...song.value, ...r };
}
</script>

<template>
  <div v-if="error" class="min-h-[100dvh] flex flex-col items-center justify-center gap-3 px-6 text-center">
    <div class="text-4xl">🎵</div>
    <p class="text-sm text-ink-600">{{ error }}</p>
    <button v-if="!publicView" class="text-sm font-bold text-rose-700 hover:underline" @click="router.push('/music/songs')">Back to the library</button>
  </div>
  <div v-else-if="!song" class="min-h-[100dvh] flex items-center justify-center text-sm text-ink-400">Loading song…</div>

  <SongPractice v-else :song="song">
    <template #top="{ dark }">
      <div class="shrink-0 px-3 py-2 flex items-center gap-2" :class="dark ? 'bg-black text-ink-200' : 'bg-gradient-to-r from-rose-700 to-rose-800 text-white'">
        <button v-if="!publicView" class="h-8 px-2 rounded-lg hover:bg-white/10 flex items-center gap-1 text-xs font-bold" @click="back">
          <svg class="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path stroke-linecap="round" stroke-linejoin="round" d="m15 18-6-6 6-6"/></svg>
          Songs
        </button>
        <div v-else class="flex items-center gap-2 px-1">
          <img :src="LOGO" alt="" class="w-6 h-6 rounded-full" />
          <span class="text-[11px] font-bold uppercase tracking-widest opacity-90">JBC Pasig · Music Team</span>
        </div>
        <div class="flex-1" />
        <a
          v-if="!publicView && song.source_pdf"
          :href="song.source_pdf" target="_blank" rel="noopener"
          class="h-8 px-2.5 rounded-lg hover:bg-white/10 flex items-center text-xs font-bold"
        >PDF</a>
        <button v-if="canEdit" class="h-8 px-2.5 rounded-lg hover:bg-white/10 text-xs font-bold" @click="shareOpen = true">Share</button>
        <button
          v-if="canEdit"
          class="h-8 px-2.5 rounded-lg hover:bg-white/10 text-xs font-bold disabled:opacity-50"
          :disabled="duplicating"
          title="Make an editable copy, e.g. for a new version"
          @click="duplicate"
        >{{ duplicating ? "Copying…" : "Duplicate" }}</button>
        <button
          v-if="canEdit"
          class="h-8 px-3 rounded-lg bg-white/15 hover:bg-white/25 text-xs font-bold"
          @click="router.push(`/music/songs/${encodeURIComponent(song.name)}/edit`)"
        >Edit</button>
      </div>
      <div v-if="canEdit && song.needs_review" class="shrink-0 px-4 py-1.5 bg-amber-100 text-amber-900 text-[11px] font-semibold">
        Imported from PDF. Check the chords, then mark it reviewed in Edit.
      </div>
    </template>
  </SongPractice>

  <ShareLink
    v-if="shareOpen && song"
    :title="song.title"
    kind="song"
    :enabled="!!song.share_enabled"
    :url="song.share_url"
    :set-shared="setShare"
    @close="shareOpen = false"
  />
</template>
