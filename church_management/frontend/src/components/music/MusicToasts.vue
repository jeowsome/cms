<script setup>
import { useMusicToasts } from "@/composables/useMusicToasts";

const { toasts, dismissToast } = useMusicToasts();

const TONES = {
  success: { ring: "ring-emerald-200", icon: "bg-emerald-100 text-emerald-700", bar: "bg-emerald-500" },
  error: { ring: "ring-rose-200", icon: "bg-rose-100 text-rose-700", bar: "bg-rose-500" },
  warning: { ring: "ring-amber-200", icon: "bg-amber-100 text-amber-700", bar: "bg-amber-500" },
  info: { ring: "ring-stone-200", icon: "bg-stone-100 text-stone-700", bar: "bg-stone-500" },
};

async function run(t) {
  dismissToast(t.id);
  await t.action.run();
}
</script>

<template>
  <Teleport to="body">
    <div
      class="pointer-events-none fixed inset-x-0 bottom-20 z-[80] flex flex-col items-center gap-2 px-4 md:bottom-6 md:right-6 md:left-auto md:items-end"
      aria-live="polite"
    >
      <TransitionGroup name="mt-toast">
        <div
          v-for="t in toasts"
          :key="t.id"
          class="pointer-events-auto relative w-full max-w-sm overflow-hidden rounded-2xl bg-white shadow-xl ring-1"
          :class="TONES[t.tone].ring"
          role="status"
        >
          <div class="flex items-start gap-3 p-3.5 pr-10">
            <span class="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full" :class="TONES[t.tone].icon">
              <svg v-if="t.tone === 'success'" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="m4.5 12.75 6 6 9-13.5" /></svg>
              <svg v-else-if="t.tone === 'error'" class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 9v3.75m0 3.75h.008M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>
              <svg v-else class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.25 11.25h1.5v5.25M12 7.5h.008M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" /></svg>
            </span>
            <div class="min-w-0 flex-1">
              <p class="text-sm font-semibold text-stone-900">{{ t.title }}</p>
              <p v-if="t.body" class="mt-0.5 text-[13px] leading-snug text-stone-500">{{ t.body }}</p>
              <button
                v-if="t.action"
                class="mt-2 rounded-lg bg-stone-900 px-3 py-1.5 text-xs font-bold text-white hover:bg-stone-700"
                @click="run(t)"
              >{{ t.action.label }}</button>
            </div>
          </div>
          <button
            class="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-lg text-stone-400 hover:bg-stone-100 hover:text-stone-600"
            aria-label="Dismiss"
            @click="dismissToast(t.id)"
          >
            <svg class="h-3.5 w-3.5" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18 18 6M6 6l12 12" /></svg>
          </button>
          <div class="absolute inset-x-0 bottom-0 h-0.5 bg-stone-100">
            <div class="mt-toast-bar h-full" :class="TONES[t.tone].bar" :style="{ animationDuration: t.duration + 'ms' }" />
          </div>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.mt-toast-enter-active { transition: all 0.24s cubic-bezier(0.16, 1, 0.3, 1); }
.mt-toast-leave-active { transition: all 0.18s ease-in; }
.mt-toast-enter-from { opacity: 0; transform: translateY(12px) scale(0.97); }
.mt-toast-leave-to { opacity: 0; transform: translateX(16px); }
.mt-toast-bar { transform-origin: left center; animation-name: mt-toast-progress; animation-timing-function: linear; animation-fill-mode: forwards; }
@keyframes mt-toast-progress { from { transform: scaleX(1); } to { transform: scaleX(0); } }
@media (prefers-reduced-motion: reduce) {
  .mt-toast-enter-active, .mt-toast-leave-active { transition: none; }
}
</style>
