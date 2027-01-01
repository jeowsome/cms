<script setup>
/** The printed yearly reports against the system's own records. */
import { computed } from "vue";
import { MONTHS, peso } from "./money";

const props = defineProps({ rows: { type: Array, required: true }, chain: { type: Object, default: null } });
const rows = computed(() => props.rows.filter((r) => r.months));
function giving(r) {
  if (!r.services_printed) return r.printed ? "Printed report has no list of giving" : "No printed report yet";
  const d = r.services - r.services_printed;
  return Math.abs(d) < 0.01 ? "Same as the printed report" : `${peso(Math.abs(d))} ${d > 0 ? "more" : "less"} than printed`;
}
const covered = (r, what) => r.months[what].filter((s) => s === "full").length;
function spending(r) {
  const n = covered(r, "disbursements");
  if (n === 12) return r.printed ? `${peso(r.spent)} here, ${peso(r.spent_printed)} printed` : "Every month is recorded";
  return r.spent_printed ? `${peso(r.spent_printed - r.spent)} is only in the printed report` : "Months are missing";
}
</script>

<template>
  <div class="grid gap-8">
    <div>
      <div v-for="r in rows" :key="r.year" class="grid gap-x-8 gap-y-3 border-t border-[#d5dee8] py-4 sm:grid-cols-[4rem_1fr_1fr]">
        <b class="fr-head text-xl">{{ r.year }}</b>
        <div v-for="w in ['collections', 'disbursements']" :key="w">
          <b>{{ w === "collections" ? "Giving" : "Spending" }}</b>
          <div class="my-1.5 flex gap-[3px]" role="img" :aria-label="`${covered(r, w)} of 12 months fully recorded`">
            <i v-for="(s, m) in r.months[w]" :key="m" class="h-3.5 flex-1 rounded-sm" :title="`${MONTHS[m]}: ${s === 'full' ? 'recorded' : s === 'part' ? 'partly recorded' : 'missing'}`"
               :style="s === 'full' ? { background: '#1f6feb' } : s === 'part' ? { background: 'repeating-linear-gradient(135deg,#1f6feb 0 3px,#dbe7f5 3px 6px)' } : { boxShadow: 'inset 0 0 0 1.5px #b9c7d6' }" />
          </div>
          <span class="fr-mute">{{ w === "collections" ? giving(r) : spending(r) }}</span>
        </div>
      </div>
      <p class="fr-mute border-t border-[#d5dee8] pt-3">Each block is a month, January to December: blue is recorded, striped is partly recorded, empty is missing.</p>
    </div>
    <div v-if="chain" class="grid gap-4">
      <h3 class="fr-h3">Does the money follow from one report to the next?</h3>
      <div class="grid gap-x-10 gap-y-6 md:grid-cols-2">
        <dl class="tabular-nums">
          <div class="fr-sum"><dt>Money on hand, {{ chain.from }} printed report</dt><dd>{{ peso(chain.start) }}</dd></div>
          <template v-for="s in chain.steps" :key="s.year">
            <div class="fr-sum"><dt>{{ s.year }} collected{{ s.source === "printed" ? ", printed" : "" }}</dt><dd>+ {{ peso(s.in) }}</dd></div>
            <div class="fr-sum"><dt>{{ s.year }} spent{{ s.source === "printed" ? ", printed" : "" }}</dt><dd>− {{ peso(s.out) }}</dd></div>
          </template>
          <div class="fr-sum fr-sum-total"><dt>We should have</dt><dd>{{ peso(chain.expected) }}</dd></div>
        </dl>
        <div>
          <div class="fr-big">{{ peso(Math.abs(chain.difference)) }}</div>
          <b class="block text-lg">{{ chain.difference >= 0 ? "more" : "less" }} was counted than the reports explain</b>
          <p class="fr-mute mt-1">We counted {{ peso(chain.counted) }}. The difference can be giving that was never recorded, or bills that someone else paid and that we still owe. Until it is explained, treat it as money to keep, not to spend.</p>
        </div>
      </div>
    </div>
  </div>
</template>
