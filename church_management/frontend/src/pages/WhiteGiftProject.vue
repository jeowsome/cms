<script setup>
import { computed, reactive, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import { useUnsaved } from "@/utils/unsaved";
import { useQuery, useQueryCache } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import { useSessionStore } from "@/stores/session";
import PageHeader from "@/components/PageHeader.vue";
import AppButton from "@/components/AppButton.vue";
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";
import MathInput from "@/components/MathInput.vue";
import WgModal from "@/components/whitegift/WgModal.vue";
import WgStatus from "@/components/whitegift/WgStatus.vue";
import WgAssigneePicker from "@/components/whitegift/WgAssigneePicker.vue";

const route = useRoute();
const router = useRouter();
const queryCache = useQueryCache();
const session = useSessionStore();

const { data: project, isPending, error } = useQuery({
  key: () => ["wg-project", route.params.name],
  query: () => call("church_management.api.white_gift.get_project", { name: route.params.name }),
  refetchOnWindowFocus: false,
});

const FIELDS = ["project_name", "progress", "assigned_to_type", "department", "worker", "target_date", "description"];
const form = reactive({});
const dirty = computed(() => project.value && FIELDS.some((f) => (form[f] ?? "") !== (project.value[f] ?? "")));
watch(project, (p) => {
  if (!p) return;
  for (const f of FIELDS) form[f] = p[f] ?? "";
  form.progress = Number(p.progress || 0);
}, { immediate: true });

const previewStatus = computed(() => (form.progress >= 100 ? "Completed" : form.progress > 0 ? "In Progress" : "Not Started"));

function apply(doc) {
  queryCache.setQueryData(["wg-project", doc.name], doc);
  queryCache.invalidateQueries({ key: ["wg-projects"] });
}

const saving = ref(false);
const saveError = ref("");
async function save() {
  saving.value = true;
  saveError.value = "";
  try {
    apply(await call("church_management.api.white_gift.save_project", { doc: { name: project.value.name, ...form } }));
  } catch (e) {
    saveError.value = e.messages?.[0] || e.message;
  } finally {
    saving.value = false;
  }
}
useUnsaved(() => dirty.value);
onBeforeRouteLeave(() => {
  if (dirty.value && !window.confirm("You have unsaved changes. Leave without saving?")) return false;
});

// ---------------------------------------------------------------------------
// Budget adjustment
// ---------------------------------------------------------------------------
const adjustOpen = ref(false);
const adjust = reactive({ amount: 0, reason: "" });
const adjustSaving = ref(false);
const adjustError = ref("");
function openAdjust() {
  adjust.amount = project.value.budget_allotted;
  adjust.reason = "";
  adjustError.value = "";
  adjustOpen.value = true;
}
const poolAfter = computed(() => (project.value?.position?.remaining || 0) - ((adjust.amount || 0) - (project.value?.budget_allotted || 0)));
async function saveAdjust() {
  adjustSaving.value = true;
  adjustError.value = "";
  try {
    apply(await call("church_management.api.white_gift.adjust_budget", { name: project.value.name, new_amount: adjust.amount, reason: adjust.reason }));
    adjustOpen.value = false;
  } catch (e) {
    adjustError.value = e.messages?.[0] || e.message;
  } finally {
    adjustSaving.value = false;
  }
}

// ---------------------------------------------------------------------------
// Comments
// ---------------------------------------------------------------------------
const comment = ref("");
const posting = ref(false);
async function postComment() {
  if (!comment.value.trim()) return;
  posting.value = true;
  try {
    const comments = await call("church_management.api.white_gift.add_comment", { name: project.value.name, content: comment.value });
    queryCache.setQueryData(["wg-project", project.value.name], { ...project.value, comments });
    queryCache.invalidateQueries({ key: ["wg-projects"] });
    comment.value = "";
  } catch (e) {
    alert(e.messages?.[0] || e.message);
  } finally {
    posting.value = false;
  }
}
async function deleteComment(c) {
  if (!window.confirm("Delete this comment?")) return;
  try {
    const comments = await call("church_management.api.white_gift.delete_comment", { comment: c.name });
    queryCache.setQueryData(["wg-project", project.value.name], { ...project.value, comments });
  } catch (e) {
    alert(e.messages?.[0] || e.message);
  }
}

// ---------------------------------------------------------------------------
// Delete project
// ---------------------------------------------------------------------------
const canDelete = computed(() => project.value && !project.value.budget_adjustments.length && !Number(project.value.progress));
const deleteOpen = ref(false);
async function removeProject() {
  try {
    await call("church_management.api.white_gift.delete_project", { name: project.value.name });
    deleteOpen.value = false;
    queryCache.invalidateQueries({ key: ["wg-projects"] });
    router.push("/white-gift/projects");
  } catch (e) {
    alert(e.messages?.[0] || e.message);
  }
}

function fmtDateTime(v) {
  return v ? new Date(String(v).replace(" ", "T")).toLocaleString("en-US", { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" }) : "";
}
function initials(name) {
  return String(name || "?").split(/[\s@.]+/).filter(Boolean).slice(0, 2).map((s) => s[0].toUpperCase()).join("");
}
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-5xl mx-auto w-full">
    <RouterLink :to="{ path: '/white-gift/projects', query: project ? { year: project.budget_year } : {} }" class="text-xs text-gray-500 hover:text-gray-800">← White Gift Projects</RouterLink>

    <div v-if="isPending" class="mt-3 h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="mt-3 p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>

    <template v-else-if="project">
      <PageHeader :title="project.project_name" :subtitle="`${project.name} · ${project.budget_year} projects, paid from the ${project.budget_year - 1} White Gift`">
        <template #actions>
          <WgStatus :status="project.status" />
        </template>
      </PageHeader>

      <div class="grid grid-cols-1 lg:grid-cols-5 gap-4">
        <div class="lg:col-span-3 space-y-4">
          <!-- Details -->
          <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 space-y-4">
            <h2 class="text-sm font-bold text-gray-800">Details</h2>
            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Project name</label>
              <input v-model="form.project_name" type="text" class="cm-field" />
            </div>
            <div>
              <div class="flex items-center justify-between mb-1.5">
                <label for="wg-progress" class="text-xs font-semibold text-gray-500 uppercase tracking-wide">Progress</label>
                <WgStatus :status="previewStatus" />
              </div>
              <div class="flex items-center gap-3">
                <input id="wg-progress" v-model.number="form.progress" type="range" min="0" max="100" step="5" class="flex-1 accent-brand-600" />
                <div class="relative w-20">
                  <input v-model.number="form.progress" type="number" min="0" max="100" class="cm-field text-right tabular pr-7" aria-label="Progress percent" />
                  <span class="absolute right-3 top-1/2 -translate-y-1/2 text-sm text-gray-400">%</span>
                </div>
              </div>
              <p class="text-[11px] text-gray-400 mt-1">Status follows progress: 0% Not Started, 1–99% In Progress, 100% Completed.</p>
            </div>
            <WgAssigneePicker v-model:type="form.assigned_to_type" v-model:department="form.department" v-model:worker="form.worker" />
            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Target date</label>
              <input v-model="form.target_date" type="date" class="cm-field" />
            </div>
            <div>
              <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Description</label>
              <textarea v-model="form.description" rows="3" class="cm-field !h-auto py-2" />
            </div>
            <p v-if="saveError" class="text-sm text-red-600">{{ saveError }}</p>
            <div class="flex items-center justify-between gap-2">
              <AppButton v-if="canDelete" variant="ghost" size="sm" @click="deleteOpen = true">Delete project</AppButton>
              <span v-else />
              <AppButton :loading="saving" :disabled="!dirty" @click="save">Save changes</AppButton>
            </div>
          </div>

          <!-- Comments -->
          <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
            <h2 class="text-sm font-bold text-gray-800 mb-3">Comments &amp; updates</h2>
            <ol class="space-y-3 mb-4">
              <li v-for="c in project.comments" :key="c.name" class="flex gap-3">
                <template v-if="c.comment_type === 'Info'">
                  <span class="w-8 shrink-0 flex justify-center"><span class="w-2 h-2 mt-1.5 rounded-full bg-gray-300" /></span>
                  <p class="text-xs text-gray-500 flex-1">
                    <span v-html="c.content" />
                    <span class="text-gray-400"> · {{ c.owner }} · {{ fmtDateTime(c.creation) }}</span>
                  </p>
                </template>
                <template v-else>
                  <span class="w-8 h-8 shrink-0 rounded-full bg-brand-100 text-brand-700 text-xs font-bold flex items-center justify-center">{{ initials(c.comment_by || c.owner) }}</span>
                  <div class="flex-1 min-w-0 rounded-xl bg-gray-50 px-3 py-2">
                    <div class="flex items-center gap-2 text-xs">
                      <span class="font-semibold text-gray-800">{{ c.comment_by || c.owner }}</span>
                      <span class="text-gray-400">{{ fmtDateTime(c.creation) }}</span>
                      <button v-if="c.owner === session.user" type="button" class="ml-auto text-gray-300 hover:text-red-600" aria-label="Delete comment" @click="deleteComment(c)">✕</button>
                    </div>
                    <p class="text-sm text-gray-700 whitespace-pre-line break-words" v-html="c.content" />
                  </div>
                </template>
              </li>
              <li v-if="!project.comments.length" class="text-sm text-gray-400">No comments yet.</li>
            </ol>
            <textarea v-model="comment" rows="3" class="cm-field !h-auto py-2" placeholder="Write an update or question…" @keydown.ctrl.enter="postComment" @keydown.meta.enter="postComment" />
            <div class="flex justify-end mt-2">
              <AppButton size="sm" :loading="posting" :disabled="!comment.trim()" @click="postComment">Post comment</AppButton>
            </div>
          </div>
        </div>

        <!-- Budget -->
        <div class="lg:col-span-2 space-y-4">
          <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
            <div class="flex items-center justify-between mb-2">
              <h2 class="text-sm font-bold text-gray-800">Budget</h2>
              <AppButton size="sm" variant="outline" @click="openAdjust">Adjust budget</AppButton>
            </div>
            <CurrencyDisplay :value="project.budget_allotted" size="lg" />
            <dl class="mt-2 text-sm space-y-1">
              <div class="flex justify-between"><dt class="text-gray-500">Initial budget</dt><dd><CurrencyDisplay :value="project.initial_budget" /></dd></div>
              <div class="flex justify-between"><dt class="text-gray-500">Net adjustments</dt><dd><CurrencyDisplay :value="project.budget_allotted - project.initial_budget" :colored="project.budget_allotted !== project.initial_budget" /></dd></div>
              <div class="flex justify-between border-t border-gray-100 pt-1"><dt class="text-gray-500">{{ project.budget_year }} pool not yet allotted</dt><dd><CurrencyDisplay :value="project.position.remaining" colored /></dd></div>
            </dl>
          </div>

          <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-4">
            <h2 class="text-sm font-bold text-gray-800 mb-2">Adjustment history</h2>
            <p v-if="!project.budget_adjustments.length" class="text-sm text-gray-400">No adjustments. The budget is still the initial amount.</p>
            <ol class="space-y-3">
              <li v-for="a in project.budget_adjustments" :key="a.name" class="text-sm border-l-2 pl-3" :class="a.change < 0 ? 'border-amber-300' : 'border-brand-300'">
                <div class="flex flex-wrap items-baseline gap-x-2">
                  <CurrencyDisplay :value="a.previous_amount" size="xs" /> <span class="text-gray-400">→</span> <CurrencyDisplay :value="a.new_amount" weight="bold" />
                  <span class="text-xs" :class="a.change < 0 ? 'text-amber-700' : 'text-brand-700'">({{ a.change > 0 ? "+" : "" }}{{ a.change.toLocaleString("en-PH", { minimumFractionDigits: 2 }) }})</span>
                </div>
                <p class="text-gray-700">{{ a.reason }}</p>
                <p class="text-[11px] text-gray-400">{{ a.adjusted_by }} · {{ fmtDateTime(a.adjusted_on) }}</p>
              </li>
            </ol>
          </div>
        </div>
      </div>
    </template>

    <WgModal :open="adjustOpen" title="Adjust budget" subtitle="The old amount, new amount, reason, who and when are kept in the history." @close="adjustOpen = false">
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">New budget</label>
        <MathInput v-model="adjust.amount" />
        <p class="text-[11px] mt-1 text-gray-400">
          Now <CurrencyDisplay :value="project?.budget_allotted || 0" size="xs" />.
          Pool left after this: <CurrencyDisplay :value="poolAfter" size="xs" colored />
        </p>
      </div>
      <div>
        <label class="block text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1.5">Reason *</label>
        <textarea v-model="adjust.reason" rows="3" class="cm-field !h-auto py-2" placeholder="e.g. Supplier quote came in higher" />
      </div>
      <p v-if="adjustError" class="text-sm text-red-600">{{ adjustError }}</p>
      <template #footer>
        <AppButton variant="outline" class="flex-1" @click="adjustOpen = false">Cancel</AppButton>
        <AppButton class="flex-1" :loading="adjustSaving" :disabled="!adjust.reason.trim() || adjust.amount === project?.budget_allotted" @click="saveAdjust">Save adjustment</AppButton>
      </template>
    </WgModal>

    <WgModal :open="deleteOpen" title="Delete this project?" @close="deleteOpen = false">
      <p class="text-sm text-gray-600">Its budget goes back to the pool. Projects that have started or have adjustments can't be deleted — adjust their budget to zero instead.</p>
      <template #footer>
        <AppButton variant="outline" class="flex-1" @click="deleteOpen = false">Keep</AppButton>
        <AppButton variant="danger" class="flex-1" @click="removeProject">Delete</AppButton>
      </template>
    </WgModal>
  </div>
</template>
