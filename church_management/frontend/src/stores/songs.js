import { defineStore } from "pinia";
import { computed, ref } from "vue";
import { call } from "@/composables/useFrappeApi";

const API = "church_management.api.songs.";

export const useSongsStore = defineStore("songs", () => {
  const songs = ref([]);
  const tags = ref([]);
  const loaded = ref(false);
  const loading = ref(false);

  const tagColor = computed(() => Object.fromEntries(tags.value.map((t) => [t.name, t.color])));

  async function load(force = false) {
    if (loaded.value && !force) return;
    loading.value = true;
    try {
      const r = await call(API + "list_songs");
      songs.value = r.songs || [];
      tags.value = r.tags || [];
      loaded.value = true;
    } finally {
      loading.value = false;
    }
  }

  async function loadTags() {
    tags.value = (await call(API + "list_tags")) || [];
  }

  /** Song matches the text query on title or artist (lyrics are searched server-side). */
  function matches(song, q) {
    if (!q) return true;
    const hay = `${song.title} ${song.artist || ""}`.toLowerCase();
    return q.toLowerCase().split(/\s+/).every((w) => hay.includes(w));
  }

  /**
   * Copy a song (lyrics, chords, key, tags, notes) as "<title> (copy)" and
   * return the new song's name. The original is not touched.
   */
  async function duplicate(name) {
    const src = await call(API + "get_song", { name });
    const copy = await call(API + "save_song", {
      data: {
        title: `${src.title} (copy)`,
        language: src.language,
        artist: src.artist,
        song_key: src.song_key,
        tempo: src.tempo,
        time_signature: src.time_signature,
        chart: src.chart,
        notes: src.notes,
        youtube_url: src.youtube_url,
        source_pdf: src.source_pdf,
        needs_review: src.needs_review,
        tags: (src.tags || []).map((t) => t.name),
      },
    });
    load(true).catch(() => {});
    return copy.name;
  }

  return { songs, tags, loaded, loading, tagColor, load, loadTags, matches, duplicate, API };
});
