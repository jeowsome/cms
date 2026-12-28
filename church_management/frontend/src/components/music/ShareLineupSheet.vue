<script setup>
/** Preview a service's lineup as a message, then share it (Messenger etc.) or copy it. */
import { ref } from "vue";
import { toast } from "@/composables/useMusicToasts";
import MusicSheet from "@/components/music/MusicSheet.vue";

const props = defineProps({
  text: { type: String, required: true },
  subtitle: { type: String, default: "" },
});
const emit = defineEmits(["close"]);

const message = ref(props.text);
const box = ref(null);
const error = ref("");
// Phones list Messenger in their own share menu; many computers have none.
const canShare = typeof navigator !== "undefined" && !!navigator.share;

async function share() {
  error.value = "";
  try {
    await navigator.share({ text: message.value });
    emit("close");
  } catch (e) {
    if (e?.name !== "AbortError") error.value = "Sharing didn't open. Copy the message instead.";
  }
}
async function copy() {
  error.value = "";
  try {
    await navigator.clipboard.writeText(message.value);
    toast({ title: "Lineup copied", body: "Paste it in your Messenger chat." });
    emit("close");
  } catch {
    box.value?.select();
    error.value = "Couldn't copy it for you. The message is selected, so copy it from there.";
  }
}
</script>

<template>
  <MusicSheet eyebrow="Share lineup" title="Send to the group chat" :subtitle="subtitle" @close="emit('close')">
    <label class="block">
      <span class="mb-1 block text-xs font-semibold text-stone-600">Message <span class="font-normal text-stone-500">· you can edit it before sending</span></span>
      <textarea
        ref="box" v-model="message"
        :rows="Math.min(18, text.split('\n').length + 1)"
        class="block w-full resize-none rounded-2xl border border-stone-200 bg-stone-50 p-3 text-base leading-relaxed text-stone-900 outline-none focus:border-rose-300 focus:ring-2 focus:ring-rose-100 md:text-sm"
      />
    </label>
    <p v-if="error" class="mt-2 text-sm font-medium text-rose-700" role="alert">{{ error }}</p>
    <template #footer>
      <button
        class="min-h-[44px] rounded-xl px-4 text-sm font-bold disabled:opacity-50"
        :class="canShare ? 'bg-white text-stone-800 ring-1 ring-stone-200 hover:bg-stone-50' : 'bg-rose-700 text-white hover:bg-rose-800'"
        :disabled="!message.trim()"
        @click="copy"
      >Copy</button>
      <button
        v-if="canShare"
        class="min-h-[44px] rounded-xl bg-rose-700 px-5 text-sm font-bold text-white hover:bg-rose-800 disabled:opacity-50"
        :disabled="!message.trim()"
        @click="share"
      >Share</button>
    </template>
  </MusicSheet>
</template>
