<script setup>
/** A dismissible nudge on My schedule to turn on phone notifications. */
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { deviceSubscription, pushState } from "@/pwa";

const KEY = "cm-push-promo-dismissed";
const router = useRouter();
const show = ref(false);
const iosInstall = ref(false);

onMounted(async () => {
  if (localStorage.getItem(KEY)) return;
  const state = pushState();
  if (state !== "ready" && state !== "install-first") return;
  if (state === "ready" && Notification.permission === "granted" && (await deviceSubscription().catch(() => null))) return;
  iosInstall.value = state === "install-first";
  show.value = true;
});

function dismiss() {
  localStorage.setItem(KEY, "1");
  show.value = false;
}

function setUp() {
  router.push({ path: "/music/profile", hash: "#app-notifications" });
}
const APP_ICON = "/assets/church_management/images/pwa/icon-192.png";
</script>

<template>
  <div v-if="show" class="flex items-center gap-3 rounded-2xl bg-white p-3 pr-2 shadow-sm ring-1 ring-stone-200 md:p-4">
    <img :src="APP_ICON" alt="" class="h-10 w-10 shrink-0 rounded-xl" />
    <p class="min-w-0 flex-1 text-[13px] leading-snug text-stone-700">
      <span class="block font-bold text-stone-900">Get alerts on your phone</span>
      {{ iosInstall ? "Add JBC Music Team to your Home Screen to be notified when you're scheduled or asked to swap." : "Be notified when you're scheduled, asked to fill in or swap." }}
    </p>
    <button class="shrink-0 rounded-full bg-[#A91038] px-3.5 py-1.5 text-[13px] font-bold text-white hover:bg-[#8a0d2e]" @click="setUp">Set up</button>
    <button class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-stone-400 hover:text-stone-700" aria-label="Don't show again" @click="dismiss">
      <svg class="h-4 w-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
    </button>
  </div>
</template>
