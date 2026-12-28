/**
 * Pages with unsaved edits register a check here, so an app update never
 * reloads the page under someone's work (App.vue shows a banner instead).
 */
import { onBeforeUnmount } from "vue";

const checks = new Set();

/** Call in a component's setup with a function that returns true while there are unsaved changes. */
export function useUnsaved(fn) {
  checks.add(fn);
  onBeforeUnmount(() => checks.delete(fn));
}

export function hasUnsaved() {
  for (const fn of checks) {
    try {
      if (fn()) return true;
    } catch {
      /* a check that throws counts as clean */
    }
  }
  return false;
}
