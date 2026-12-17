<script setup>
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";

/** Assigned to: a department or a church worker. */
const type = defineModel("type", { type: String, default: "" });
const department = defineModel("department", { type: String, default: "" });
const worker = defineModel("worker", { type: String, default: "" });
defineProps({ disabled: { type: Boolean, default: false } });

const { data } = useQuery({
  key: ["wg-assignees"],
  query: () => call("church_management.api.white_gift.get_assignees"),
  staleTime: 10 * 60 * 1000,
});

function pick(t) {
  if (type.value === t) return;
  type.value = t;
  department.value = "";
  worker.value = "";
}
</script>

<template>
  <div>
    <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Assigned to</label>
    <div class="flex gap-2 mb-2" role="group" aria-label="Assign to">
      <button
        v-for="t in [{ v: '', l: 'Nobody yet' }, { v: 'Department', l: 'Department' }, { v: 'Worker', l: 'Worker' }]" :key="t.v"
        type="button" :disabled="disabled"
        class="px-3 py-1.5 rounded-lg text-xs font-semibold border"
        :class="type === t.v || (!type && !t.v) ? 'bg-brand-50 text-brand-700 border-brand-100' : 'bg-white text-gray-500 border-gray-200 hover:bg-gray-50'"
        @click="pick(t.v)"
      >{{ t.l }}</button>
    </div>
    <select v-if="type === 'Department'" v-model="department" class="cm-field cm-select" :disabled="disabled" aria-label="Department">
      <option value="">Choose a department…</option>
      <option v-for="d in data?.departments || []" :key="d" :value="d">{{ d }}</option>
    </select>
    <select v-else-if="type === 'Worker'" v-model="worker" class="cm-field cm-select" :disabled="disabled" aria-label="Worker">
      <option value="">Choose a worker…</option>
      <option v-for="w in data?.workers || []" :key="w.name" :value="w.name">{{ w.full_name || w.name }}</option>
    </select>
  </div>
</template>
