<script setup>
/** The last services, oldest first: a filled cell = served, a grey one = rested or missed. */
defineProps({
  history: { type: Array, default: () => [] }, // [{date, service, served}]
  size: { type: String, default: "md" }, // sm | md
});

function label(h) {
  const d = new Date(h.date + "T00:00:00");
  return `${d.toLocaleDateString("en-US", { month: "short", day: "numeric" })} ${h.service} — ${h.served ? "served" : "rested or missed"}`;
}
</script>

<template>
  <div class="flex items-center" :class="size === 'sm' ? 'gap-0.5' : 'gap-1'">
    <span
      v-for="(h, i) in history"
      :key="i"
      :title="label(h)"
      class="block rounded-[4px]"
      :class="[
        size === 'sm' ? 'h-3 w-2' : 'h-7 flex-1 min-w-[10px]',
        h.served ? (h.service === 'Morning' ? 'bg-emerald-500' : 'bg-emerald-800') : 'bg-stone-200',
      ]"
    />
  </div>
</template>
