<script setup>
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useQuery, useQueryCache } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import { usePersistedRef } from "@/composables/usePersistedRef";
import PageHeader from "@/components/PageHeader.vue";
import AppButton from "@/components/AppButton.vue";
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";
import YearSwitcher from "@/components/YearSwitcher.vue";
import MathInput from "@/components/MathInput.vue";
import WgModal from "@/components/whitegift/WgModal.vue";
import WgStatus from "@/components/whitegift/WgStatus.vue";
import WgAssigneePicker from "@/components/whitegift/WgAssigneePicker.vue";

const route = useRoute();
const router = useRouter();
const queryCache = useQueryCache();

// Collected this year funds next year's projects, so next year is the default
const pickedYear = usePersistedRef("cm-wg-projects-year", new Date().getFullYear() + 1, "session");
if (route.query.year) pickedYear.value = Number(route.query.year);

const { data, isPending, error } = useQuery({
  key: () => ["wg-projects", pickedYear.value],
  query: () => call("church_management.api.white_gift.get_overview", { budget_year: pickedYear.value }),
});
const year = computed({
  get: () => data.value?.budget_year ?? pickedYear.value,
  set: (y) => {
    pickedYear.value = y;
    router.replace({ query: {} });
  },
});
const pos = computed(() => data.value?.position);
const usedPct = computed(() => {
  const p = pos.value;
  if (!p || p.available <= 0) return p?.allotted > 0 ? 100 : 0;
  return Math.min(100, (p.allotted / p.available) * 100);
});
const showHistory = ref(false);

function refresh() {
  queryCache.invalidateQueries({ key: ["wg-projects"] });
}

// ---------------------------------------------------------------------------
// Previous balance (manual count)
// ---------------------------------------------------------------------------
const balanceModal = ref(false);
const balanceForm = reactive({ amount: 0, reason: "" });
const balanceSaving = ref(false);
const balanceError = ref("");
function openBalance() {
  balanceForm.amount = pos.value?.opening_balance || 0;
  balanceForm.reason = "";
  balanceError.value = "";
  balanceModal.value = true;
}
async function saveBalance() {
  balanceSaving.value = true;
  balanceError.value = "";
  try {
    await call("church_management.api.white_gift.set_opening_balance", {
      budget_year: year.value, amount: balanceForm.amount, reason: balanceForm.reason,
    });
    balanceModal.value = false;
    refresh();
  } catch (e) {
    balanceError.value = e.messages?.[0] || e.message;
  } finally {
    balanceSaving.value = false;
  }
}

// ---------------------------------------------------------------------------
// New project
// ---------------------------------------------------------------------------
const newModal = ref(false);
const blank = () => ({ project_name: "", budget_allotted: 0, assigned_to_type: "", department: "", worker: "", target_date: "", description: "" });
const newForm = reactive(blank());
const newSaving = ref(false);
const newError = ref("");
function openNew() {
  Object.assign(newForm, blank());
  newError.value = "";
  newModal.value = true;
}
const remainingAfter = computed(() => (pos.value?.remaining || 0) - (newForm.budget_allotted || 0));
async function createProject() {
  newSaving.value = true;
  newError.value = "";
  try {
    const doc = await call("church_management.api.white_gift.save_project", { doc: { ...newForm, budget_year: year.value } });
    newModal.value = false;
    refresh();
    router.push(`/white-gift/projects/${encodeURIComponent(doc.name)}`);
  } catch (e) {
    newError.value = e.messages?.[0] || e.message;
  } finally {
    newSaving.value = false;
  }
}

function fmtDateTime(v) {
  return v ? new Date(v.replace(" ", "T")).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" }) : "";
}
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <PageHeader title="White Gift Projects" :subtitle="`Projects for ${year}, paid from the ${year - 1} White Gift`">
      <template #actions>
        <YearSwitcher v-if="data" v-model="year" :years="data.years" />
        <AppButton @click="openNew">New project</AppButton>
      </template>
    </PageHeader>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>

    <template v-else-if="data">
      <!-- Budget pool -->
      <div class="grid grid-cols-1 md:grid-cols-5 gap-4 mb-5">
        <div class="md:col-span-3 bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
          <h2 class="text-sm font-bold text-gray-800 mb-3">Budget for {{ year }}</h2>
          <dl class="text-sm space-y-2">
            <div class="flex justify-between gap-3">
              <dt class="text-gray-600">
                White Gift collected in {{ pos.collection_year }}
                <RouterLink :to="'/white-gift'" class="text-[11px] text-brand-700 hover:underline ml-1">view</RouterLink>
                <span v-if="pos.pending_drafts.count" class="block text-[11px] text-amber-700">
                  + {{ pos.pending_drafts.count }} draft count{{ pos.pending_drafts.count === 1 ? "" : "s" }} (<CurrencyDisplay :value="pos.pending_drafts.total" size="xs" />) not submitted yet
                </span>
              </dt>
              <dd><CurrencyDisplay :value="pos.collected" /></dd>
            </div>
            <!-- The first year in the system has nothing to carry over by itself: the counted balance below is its carryover. -->
            <div v-if="pos.first_budget_year < year && !pos.from_year_opening" class="flex justify-between gap-3">
              <dt class="text-gray-600">
                Carried over from {{ year - 1 }}
                <span class="block text-[11px] text-gray-400">What was left after the {{ year - 1 }} projects.</span>
              </dt>
              <dd><CurrencyDisplay :value="pos.carried_over" :colored="pos.carried_over < 0" /></dd>
            </div>
            <div class="flex justify-between gap-3">
              <dt class="text-gray-600">
                {{ pos.first_budget_year < year && !pos.from_year_opening ? "Previous balance (counted)" : `Carried over from ${year - 1}` }}
                <RouterLink v-if="pos.from_year_opening" to="/year-opening" class="text-[11px] text-brand-700 font-semibold hover:underline ml-1">Year Opening</RouterLink>
                <button v-else type="button" class="text-[11px] text-brand-700 font-semibold hover:underline ml-1" @click="openBalance">Adjust</button>
                <button v-if="data.opening_history.length" type="button" class="text-[11px] text-gray-500 hover:underline ml-2" @click="showHistory = !showHistory">
                  {{ showHistory ? "Hide" : "History" }} ({{ data.opening_history.length }})
                </button>
                <span class="block text-[11px] text-gray-400">{{ pos.from_year_opening ? "What was left of earlier White Gifts, as confirmed by finance." : pos.first_budget_year < year ? "Actual count of earlier balances, added on top." : "What was left of earlier White Gifts, counted by hand." }}</span>
              </dt>
              <dd><CurrencyDisplay :value="pos.opening_balance" /></dd>
            </div>
            <div v-if="showHistory" class="rounded-xl bg-gray-50 p-3 text-xs space-y-2">
              <div v-for="h in data.opening_history" :key="h.name">
                <div class="flex justify-between gap-2">
                  <span class="font-semibold text-gray-700"><CurrencyDisplay :value="h.previous_amount" size="xs" /> → <CurrencyDisplay :value="h.new_amount" size="xs" weight="bold" /></span>
                  <span class="text-gray-400">{{ fmtDateTime(h.adjusted_on) }}</span>
                </div>
                <p class="text-gray-600">{{ h.reason }} <span class="text-gray-400">— {{ h.adjusted_by }}</span></p>
              </div>
            </div>
            <div class="flex justify-between gap-3 border-t border-gray-100 pt-2">
              <dt class="font-semibold">Available</dt>
              <dd><CurrencyDisplay :value="pos.available" weight="bold" /></dd>
            </div>
            <div class="flex justify-between gap-3">
              <dt class="text-gray-600">Allotted to projects</dt>
              <dd><CurrencyDisplay :value="pos.allotted" /></dd>
            </div>
            <div class="flex justify-between gap-3 border-t border-gray-100 pt-2">
              <dt class="font-bold">{{ pos.remaining < 0 ? "Over-allotted" : "Not yet allotted" }}</dt>
              <dd><CurrencyDisplay :value="pos.remaining" weight="bold" colored /></dd>
            </div>
          </dl>
          <div class="mt-3 h-2 rounded-full bg-gray-100 overflow-hidden" :title="`${usedPct.toFixed(0)}% allotted`">
            <div class="h-full rounded-full" :class="pos.remaining < 0 ? 'bg-red-500' : 'bg-brand-500'" :style="{ width: usedPct + '%' }" />
          </div>
          <p class="mt-1 text-[11px] text-gray-400">{{ usedPct.toFixed(0) }}% of the available budget is allotted.</p>
        </div>

        <div class="md:col-span-2 space-y-3">
          <div class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-[11px] text-gray-500 uppercase tracking-wide font-semibold">Projects</p>
            <p class="text-2xl font-black text-gray-900">{{ data.projects.length }}</p>
            <p class="text-xs text-gray-500">
              {{ data.projects.filter((p) => p.status === "Completed").length }} completed ·
              {{ data.projects.filter((p) => p.status === "In Progress").length }} in progress ·
              {{ data.projects.filter((p) => p.status === "Not Started").length }} not started
            </p>
          </div>
          <div v-if="data.books_balance !== null" class="bg-white rounded-2xl border border-gray-100 p-4">
            <p class="text-[11px] text-gray-500 uppercase tracking-wide font-semibold">In the books today</p>
            <CurrencyDisplay :value="data.books_balance" />
            <p class="text-xs text-gray-500 mt-1">Balance of the White Gift cash and cashless accounts. Useful when counting the previous balance.</p>
          </div>
          <p class="text-[11px] text-gray-400 px-1">
            When a project costs less than its budget, adjust the budget down to what was spent — the rest goes back to the pool and carries over to the next year.
          </p>
        </div>
      </div>

      <!-- Projects -->
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
        <div class="px-4 py-3 border-b border-gray-100 flex items-center justify-between">
          <h2 class="text-sm font-bold text-gray-800">{{ year }} projects</h2>
        </div>
        <div v-if="!data.projects.length" class="p-8 text-center text-sm text-gray-500">
          No projects for {{ year }} yet.
          <div class="mt-3"><AppButton size="sm" @click="openNew">Add the first project</AppButton></div>
        </div>
        <div v-else class="overflow-x-auto">
          <table class="min-w-full text-sm">
            <thead class="bg-gray-50/80">
              <tr class="text-[11px] font-semibold text-gray-500 uppercase tracking-wider">
                <th class="px-4 py-2.5 text-left">Project</th>
                <th class="px-3 py-2.5 text-left hidden sm:table-cell">Assigned to</th>
                <th class="px-3 py-2.5 text-left w-40">Progress</th>
                <th class="px-4 py-2.5 text-right">Budget</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-gray-100">
              <tr
                v-for="p in data.projects" :key="p.name"
                class="hover:bg-gray-50 cursor-pointer"
                tabindex="0"
                @click="router.push(`/white-gift/projects/${encodeURIComponent(p.name)}`)"
                @keydown.enter="router.push(`/white-gift/projects/${encodeURIComponent(p.name)}`)"
              >
                <td class="px-4 py-3">
                  <div class="font-semibold text-gray-900">{{ p.project_name }}</div>
                  <div class="flex items-center gap-2 mt-0.5">
                    <WgStatus :status="p.status" />
                    <span v-if="p.comment_count" class="text-[11px] text-gray-400">💬 {{ p.comment_count }}</span>
                    <span class="sm:hidden text-[11px] text-gray-500 truncate">{{ p.assigned_to }}</span>
                  </div>
                </td>
                <td class="px-3 py-3 hidden sm:table-cell">
                  <span v-if="p.assigned_to" class="text-gray-700">{{ p.assigned_to }}</span>
                  <span v-else class="text-gray-300">—</span>
                  <span v-if="p.assigned_to_type" class="block text-[10px] text-gray-400 uppercase">{{ p.assigned_to_type }}</span>
                </td>
                <td class="px-3 py-3">
                  <div class="flex items-center gap-2">
                    <div class="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden">
                      <div class="h-full rounded-full" :class="p.progress >= 100 ? 'bg-green-500' : 'bg-brand-500'" :style="{ width: (p.progress || 0) + '%' }" />
                    </div>
                    <span class="text-xs tabular text-gray-600 w-9 text-right">{{ Math.round(p.progress || 0) }}%</span>
                  </div>
                </td>
                <td class="px-4 py-3 text-right whitespace-nowrap">
                  <CurrencyDisplay :value="p.budget_allotted" weight="bold" />
                  <span v-if="p.budget_allotted !== p.initial_budget" class="block text-[10px] text-amber-700">adjusted from <CurrencyDisplay :value="p.initial_budget" size="xs" /></span>
                </td>
              </tr>
            </tbody>
            <tfoot class="bg-gray-50/80">
              <tr>
                <td class="px-4 py-2.5 font-semibold" colspan="2">Total allotted</td>
                <td class="hidden sm:table-cell" />
                <td class="px-4 py-2.5 text-right"><CurrencyDisplay :value="pos.allotted" weight="bold" /></td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </template>

    <!-- Previous balance modal -->
    <WgModal :open="balanceModal" :title="`Previous balance for ${year}`" subtitle="The counted balance from before, added to this year's budget. Every change is kept with its reason." @close="balanceModal = false">
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Amount</label>
        <MathInput v-model="balanceForm.amount" />
        <p class="text-[11px] text-gray-400 mt-1">Currently <CurrencyDisplay :value="pos?.opening_balance || 0" size="xs" />.</p>
      </div>
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Reason *</label>
        <textarea v-model="balanceForm.reason" rows="3" class="cm-field !h-auto py-2" placeholder="e.g. Counted cash box and bank balance on Dec 20" />
      </div>
      <p v-if="balanceError" class="text-sm text-red-600">{{ balanceError }}</p>
      <template #footer>
        <AppButton variant="outline" class="flex-1" @click="balanceModal = false">Cancel</AppButton>
        <AppButton class="flex-1" :loading="balanceSaving" :disabled="!balanceForm.reason.trim()" @click="saveBalance">Save</AppButton>
      </template>
    </WgModal>

    <!-- New project modal -->
    <WgModal :open="newModal" :title="`New ${year} project`" @close="newModal = false">
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Project name *</label>
        <input v-model="newForm.project_name" type="text" class="cm-field" placeholder="e.g. Sound system upgrade" />
      </div>
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Budget allotted *</label>
        <MathInput v-model="newForm.budget_allotted" />
        <p class="text-[11px] mt-1" :class="remainingAfter < 0 ? 'text-red-600 font-semibold' : 'text-gray-400'">
          Left after this project: <CurrencyDisplay :value="remainingAfter" size="xs" :colored="remainingAfter < 0" />
        </p>
      </div>
      <WgAssigneePicker v-model:type="newForm.assigned_to_type" v-model:department="newForm.department" v-model:worker="newForm.worker" />
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Target date</label>
        <input v-model="newForm.target_date" type="date" class="cm-field" />
      </div>
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Description</label>
        <textarea v-model="newForm.description" rows="3" class="cm-field !h-auto py-2" />
      </div>
      <p v-if="newError" class="text-sm text-red-600">{{ newError }}</p>
      <template #footer>
        <AppButton variant="outline" class="flex-1" @click="newModal = false">Cancel</AppButton>
        <AppButton class="flex-1" :loading="newSaving" :disabled="!newForm.project_name.trim()" @click="createProject">Create project</AppButton>
      </template>
    </WgModal>
  </div>
</template>
