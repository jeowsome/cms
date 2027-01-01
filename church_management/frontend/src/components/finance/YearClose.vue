<script setup>
/** What to finish before a year is closed, and which record each figure comes from. */
import { computed } from "vue";

const props = defineProps({ checks: { type: Array, required: true }, year: { type: Number, required: true } });
const open = computed(() => props.checks.filter((c) => !c.ok));
const sorted = computed(() => [...open.value, ...props.checks.filter((c) => c.ok)]);
// The page that each record is kept on, when it has another name
const PAGE = { Collection: "Collections", Disbursement: "Disbursements", Donation: "Donations", "Held Money Entry": "Cash on Hand", "Creditor Payable": "Creditors" };
// Kept in step with notes/year-end-finance-report-guide.md
const RECORDS = [
  ["Collection", "Tithes, offering, loose, Sunday School, mission and benevolence, per service", "One per service, dated on the day of the service, counted and submitted. Its name should carry the same date."],
  ["Disbursement", "Every expense, per month, with its purpose, department and fund", "Give each line a real purpose, not Miscellaneous. Mark it claimed when it is paid, or void it."],
  ["Disbursement Purpose", "The names used in “Where did it go?”", "Keep the same names every year, or the years cannot be compared."],
  ["Donation", "What departments receive. Only approved mission items reach a fund", "Approve mission donations. Other donations stay out of every total, so list them in the yearly report."],
  ["White Gift", "The White Gift of the year, for next year’s projects", "Submit the count before December 31, with the right year."],
  ["White Gift Project", "What the White Gift is planned for", "Charge the expense to the White Gift account with the purpose White Gift Project."],
  ["Creditor Payable", "Bills someone else paid for the church, such as the school", "Record it with the date on the bill, in the year it was paid."],
  ["Year Opening", "The counted money, and what each fund starts the year with", "Count cash and GCash on the last Sunday, then confirm it in the first days of January."],
  ["Held Money Entry", "Money that is counted but belongs to no fund yet", "Record every peso that is added or used, with the reason."],
  ["Printed Finance Report", "The yearly report as printed, to compare with", "Save the totals, the lines and the money on hand once the report is final."],
];
</script>

<template>
  <div class="grid gap-6">
    <p class="fr-lead">{{ open.length ? `${open.length} of ${checks.length} things are still open.` : "Everything is ready." }}</p>
    <ul class="grid gap-x-10 md:grid-cols-2">
      <li v-for="c in sorted" :key="c.key" class="flex gap-3 border-t border-[#d5dee8] py-4">
        <span class="mt-0.5 flex h-6 w-6 flex-none items-center justify-center rounded-full text-sm font-bold" :class="c.ok ? 'bg-[#dbe7f5] text-[#0a3f78]' : 'bg-[#ffe11a] text-[#10243a]'" aria-hidden="true">{{ c.ok ? "✓" : "!" }}</span>
        <div>
          <b class="block">{{ c.label }}<span class="sr-only">{{ c.ok ? ": done" : ": still open" }}</span></b>
          <span class="fr-mute">{{ c.detail }}</span>
          <RouterLink v-if="!c.ok && c.route" :to="c.route" class="fr-link block">Open {{ PAGE[c.doctype] || c.doctype }}</RouterLink>
          <a v-else-if="!c.ok" href="/app/printed-finance-report" class="fr-link block">Open {{ c.doctype }}</a>
        </div>
      </li>
    </ul>
    <details>
      <summary>Which record does each figure come from?</summary>
      <dl class="mt-2">
        <div v-for="[name, gives, keep] in RECORDS" :key="name" class="grid gap-x-8 gap-y-1 border-t border-[#d5dee8] py-3 md:grid-cols-[13rem_1fr_1fr]">
          <dt class="font-semibold">{{ name }}</dt><dd>{{ gives }}</dd><dd class="fr-mute">{{ keep }}</dd>
        </div>
      </dl>
    </details>
  </div>
</template>
