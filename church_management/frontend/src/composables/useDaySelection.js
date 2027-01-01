import { onBeforeUnmount, onMounted, ref } from "vue";
import { addDays } from "@/utils/calendar";

const MAX_DAYS = 31;

/**
 * Picking calendar days. Click picks one; for people who can add activities
 * (`multi()`), dragging or Shift+click picks a range, Ctrl/⌘+click adds or
 * removes a day, and `picking` makes every tap do that (phones). A click
 * outside the cells, or Escape, lets go of the selection.
 *
 * Mark the cells' grid with `data-day-grid`, and anything that may be used
 * without losing the selection with `data-keep-days`.
 */
export function useDaySelection({ multi, isBusy }) {
  const selected = ref([]); // sorted ISO dates
  const picking = ref(false);
  let anchor = null;
  let dragFrom = null;
  let dragged = false;

  const range = (a, b) => {
    const [from, to] = a <= b ? [a, b] : [b, a];
    const out = [];
    for (let d = from; d <= to && out.length < MAX_DAYS; d = addDays(d, 1)) out.push(d);
    return out;
  };
  function toggle(date) {
    const has = selected.value.includes(date);
    if (!has && selected.value.length >= MAX_DAYS) return;
    selected.value = has ? selected.value.filter((d) => d !== date) : [...selected.value, date].sort();
  }
  function clear() {
    selected.value = [];
    picking.value = false;
    anchor = null;
  }
  function click(date, e) {
    if (dragged) {
      dragged = false; // the drag already chose the days
      return;
    }
    if (multi() && e.shiftKey && anchor) selected.value = range(anchor, date);
    else if (multi() && (e.ctrlKey || e.metaKey || picking.value)) {
      toggle(date);
      anchor = date;
    } else {
      selected.value = [date];
      anchor = date;
    }
  }
  function down(date, e) {
    dragged = false;
    if (!multi() || e.pointerType !== "mouse" || e.button !== 0 || e.shiftKey || e.ctrlKey || e.metaKey) return;
    dragFrom = date;
  }
  function enter(date) {
    if (!dragFrom || (date === dragFrom && !dragged)) return;
    dragged = true;
    anchor = dragFrom;
    selected.value = range(dragFrom, date);
  }
  const up = () => {
    dragFrom = null;
    setTimeout(() => (dragged = false)); // after the click this release may cause
  };

  function outside(e) {
    if (!selected.value.length || isBusy()) return;
    if (e.target.closest?.("[data-day-grid], [data-keep-days], [data-reka-popper-content-wrapper]")) return;
    clear();
  }
  function key(e) {
    if (e.key === "Escape" && !isBusy()) clear();
  }
  // Capture: runs before a dialog's own click handler closes the dialog.
  onMounted(() => {
    document.addEventListener("click", outside, true);
    document.addEventListener("pointerup", up);
    document.addEventListener("keydown", key);
  });
  onBeforeUnmount(() => {
    document.removeEventListener("click", outside, true);
    document.removeEventListener("pointerup", up);
    document.removeEventListener("keydown", key);
  });
  return { selected, picking, clear, click, down, enter };
}
