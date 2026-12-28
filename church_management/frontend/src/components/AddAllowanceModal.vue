<script setup>
import { computed, ref } from "vue";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import AppButton from "@/components/AppButton.vue";
import PurposeCombobox from "@/components/PurposeCombobox.vue";
import SearchSelect from "@/components/SearchSelect.vue";

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  disbursementName: { type: String, required: true },
  weekNum: { type: Number, required: true },
  tableField: { type: String, required: true }, // 'disbursement_item_week_X' or 'monthly_disbursement_items'
});

const emit = defineEmits(["close", "added"]);

const form = ref({
  worker: "",
  amount: 0,
  purpose: "",
  department: "",
  source: "",
  is_planned: 0,
});

const isSaving = ref(false);

const { data: workers } = useQuery({
  key: ["workers"],
  query: () => call("church_management.api.disbursement.get_workers"),
});

const { data: departments } = useQuery({
  key: ["departments"],
  query: () => call("church_management.api.disbursement.get_departments"),
});

const { data: purposes } = useQuery({
  key: ["purposes"],
  query: () => call("church_management.api.disbursement.get_purposes"),
});

const { data: accounts } = useQuery({
  key: ["accounts"],
  query: () => call("church_management.api.disbursement.get_source_accounts"),
});

async function saveItem() {
  if (!form.value.worker || !form.value.amount) {
    alert("Please provide a worker and amount.");
    return;
  }

  isSaving.value = true;
  try {
    await call("church_management.api.disbursement.add_item", {
      disbursement_name: props.disbursementName,
      table_field: props.tableField,
      item_data: JSON.stringify({
        ...form.value,
        status: "Unclaimed"
      }),
    });
    
    // reset form
    form.value = { worker: "", amount: 0, purpose: "", department: "", source: "", is_planned: 0 };
    emit("added");
    emit("close");
  } catch (err) {
    console.error(err);
    alert(err.messages?.[0] || err.message || "Failed to add item");
  } finally {
    isSaving.value = false;
  }
}
</script>

<template>
  <Teleport to="body">
    <Transition name="modal">
      <div
        v-if="isOpen"
        class="fixed inset-0 z-[60] flex items-end sm:items-center justify-center p-4"
        @click.self="emit('close')"
      >
        <div class="absolute inset-0 bg-black/40" @click="emit('close')" />

        <div class="relative w-full max-w-md bg-white rounded-2xl shadow-xl flex flex-col">
          <div class="flex items-start justify-between px-5 pt-5 pb-3 border-b border-gray-100">
            <h3 class="text-lg font-bold text-gray-900">Add New Allowance</h3>
            <button
              @click="emit('close')"
              class="p-1.5 -mr-1 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors"
            >
              <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>

          <div class="flex-1 p-5 space-y-4 overflow-y-auto max-h-[70vh]">
            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Worker *</label>
              <SearchSelect v-model="form.worker" :options="(workers || []).map((w) => ({ value: w.name, label: w.full_name || w.name }))" placeholder="Search workers" />
            </div>

            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Amount *</label>
              <input v-model="form.amount" type="number" step="0.01" min="0" class="cm-field text-right tabular">
            </div>

            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Purpose</label>
              <PurposeCombobox v-model="form.purpose" :options="purposes || []" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Department <span class="normal-case font-normal text-gray-400">(blank = worker's default)</span></label>
              <SearchSelect v-model="form.department" :options="(departments || []).map((d) => ({ value: d.name, label: d.name }))" placeholder="Search departments" />
            </div>

            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Source</label>
              <SearchSelect v-model="form.source" :options="(accounts || []).map((a) => ({ value: a.name, label: a.account_name || a.name, hint: a.account_name ? a.name : '' }))" placeholder="Search accounts" />
            </div>

            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Is Planned</label>
              <div class="grid grid-cols-2 gap-1 rounded-xl bg-gray-100 p-1" role="radiogroup" aria-label="Is planned"><button v-for="o in [{ v: 1, l: 'Yes' }, { v: 0, l: 'No' }]" :key="o.v" type="button" role="radio" :aria-checked="Number(form.is_planned) === o.v" class="rounded-lg py-2 text-sm font-semibold transition" :class="Number(form.is_planned) === o.v ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'" @click="form.is_planned = o.v">{{ o.l }}</button></div>
            </div>
          </div>

          <div class="px-5 py-4 border-t border-gray-100 flex gap-3">
            <AppButton variant="outline" class="flex-1" @click="emit('close')">Cancel</AppButton>
            <AppButton class="flex-1" :loading="isSaving" @click="saveItem">Save Row</AppButton>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal-enter-active,
.modal-leave-active { transition: opacity 0.2s ease; }
.modal-enter-active > div:last-child,
.modal-leave-active > div:last-child { transition: transform 0.2s ease; }
.modal-enter-from,
.modal-leave-to { opacity: 0; }
.modal-enter-from > div:last-child { transform: translateY(100%); }
@media (min-width: 640px) { .modal-enter-from > div:last-child { transform: translateY(16px) scale(0.95); } }
</style>
