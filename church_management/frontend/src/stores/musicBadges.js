/**
 * Count badges for the music team pages: unread alerts per page (and new
 * sign-ups for leaders). Opening a page marks its updates seen, so its badge
 * clears; the bell's unread count follows.
 */
import { defineStore } from "pinia";
import { ref } from "vue";
import { call } from "@/composables/useFrappeApi";

const API = "church_management.api.music_schedule.";

export const useMusicBadges = defineStore("musicBadges", () => {
  const counts = ref({});
  const unread = ref(0);
  // Bumped whenever alerts are marked read here, so the bell reloads its list.
  const readTick = ref(0);
  const loaded = ref(false);
  let pending = null;

  function apply(r) {
    counts.value = r?.counts || {};
    unread.value = r?.unread || 0;
    loaded.value = true;
  }

  async function refresh() {
    // Collapse bursts (several realtime events at once) into one request.
    if (pending) return pending;
    pending = call(API + "get_badges")
      .then(apply)
      .catch(() => {})
      .finally(() => { pending = null; });
    return pending;
  }

  /** The page under `to` was opened: clear its badge now, then confirm. */
  async function markSeen(to) {
    const had = counts.value[to] || 0;
    if (had) counts.value = { ...counts.value, [to]: 0 };
    try {
      apply(await call(API + "mark_seen", { route: to }));
      if (had) readTick.value += 1;
    } catch {}
  }

  /** Badge for a nav item (its own route or any page under it). */
  function count(to) {
    return counts.value[to] || 0;
  }

  return { counts, unread, readTick, loaded, refresh, markSeen, count };
});
