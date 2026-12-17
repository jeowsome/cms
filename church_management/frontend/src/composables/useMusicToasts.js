/**
 * Toasts for the music team pages: stacked, tone-coded, with a countdown bar
 * and an optional action (e.g. Undo). One shared list for every page.
 */
import { reactive } from "vue";

const state = reactive({ items: [] });
let seq = 0;

export function dismissToast(id) {
  const i = state.items.findIndex((t) => t.id === id);
  if (i >= 0) {
    clearTimeout(state.items[i].timer);
    state.items.splice(i, 1);
  }
}

/**
 * toast("Saved") or toast({ title, body, tone: "success"|"error"|"info"|"warning",
 * action: { label, run }, duration })
 */
export function toast(input) {
  const t = typeof input === "string" ? { title: input } : { ...input };
  t.id = ++seq;
  t.tone = t.tone || "success";
  t.duration = t.duration ?? (t.action ? 6500 : 4200);
  t.timer = setTimeout(() => dismissToast(t.id), t.duration);
  state.items.push(t);
  if (state.items.length > 4) dismissToast(state.items[0].id);
  return t.id;
}

export function toastError(e, fallback = "Something went wrong.") {
  return toast({ title: e?.message || fallback, tone: "error", duration: 6000 });
}

export function useMusicToasts() {
  return { toasts: state.items, toast, toastError, dismissToast };
}
