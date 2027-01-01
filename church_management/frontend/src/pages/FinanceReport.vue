<script setup>
/**
 * The finance report for leaders, told as plain questions, in the style of the
 * "JBC finances 2026" poster. What it says comes from finance_insights.py.
 */
import { computed, ref, watch } from "vue";
import { useQuery } from "@pinia/colada";
import "@fontsource-variable/outfit";
import "@fontsource-variable/work-sans";
import "@/components/finance/report.css";
import { call } from "@/composables/useFrappeApi";
import CoinYears from "@/components/finance/CoinYears.vue";
import GivingHeat from "@/components/finance/GivingHeat.vue";
import MoneyFlow from "@/components/finance/MoneyFlow.vue";
import MonthScatter from "@/components/finance/MonthScatter.vue";
import ReportsAgree from "@/components/finance/ReportsAgree.vue";
import YearClose from "@/components/finance/YearClose.vue";
import YearCompare from "@/components/finance/YearCompare.vue";
import { MONTHS, peso, plain } from "@/components/finance/money";

const LOGO = "/assets/church_management/images/jbc-logo-192.png";
const books = ref([]); // the years kept in this system
const year = ref(null); // null: the latest year with a finished month
const { data, error, refetch } = useQuery({
  key: () => ["finance-insights", year.value || "latest"],
  // Years before this system are told from their printed report
  query: () => call(`church_management.api.${year.value && !books.value.includes(year.value) ? "finance_past_years" : "finance_insights"}.get`, { year: year.value }),
  refetchOnWindowFocus: false,
});
const { data: whole } = useQuery({ key: ["finance-report-whole-years"], query: () => call("church_management.api.printed_reports.get"), refetchOnWindowFocus: false });
const shown = ref(null); // the last answer stays while another year loads
watch(data, (v) => {
  if (!v) return;
  shown.value = v;
  if (v.years) books.value = v.years;
}, { immediate: true });
const choices = computed(() => [...new Set([...(whole.value || []).filter((r) => r.source).map((r) => r.year), ...books.value])].sort((a, b) => a - b));
const busy = computed(() => !!year.value && !error.value && year.value !== shown.value?.year);
function pick(y) {
  if (!choices.value.includes(y) || y === d.value?.year) return;
  year.value = y;
  go("fr-top");
}
const d = computed(() => (shown.value?.year ? shown.value : null));
const t = computed(() => d.value.totals);
const period = computed(() => (d.value.whole ? `January to December ${d.value.year}` : `January to ${d.value.until} ${d.value.year}`));

const room = computed(() => Math.max((t.value.began || 0) + t.value.received, t.value.spent)); // what a full strip stands for
const TONES = { act: ["Decide now", "fr-act"], watch: ["Keep watching", "fr-watch"], good: ["Going well", "fr-good"], note: ["Good to know", "fr-note"] };
const PAST = { watch: "Was a concern", good: "Went well" };
const tone = (k) => (d.value.past && PAST[k]) || TONES[k][0];
const tally = computed(() => Object.keys(TONES).map((k) => [k, d.value.insights.filter((i) => i.tone === k).length]).filter(([, n]) => n));

/** ₱100 shared out in whole coins, so that they always add up to 100. */
const coins = computed(() => {
  const all = Object.entries(d.value.spent_by), sum = all.reduce((s, [, v]) => s + v, 0);
  if (!sum) return [];
  const top = all.slice(0, 5), rest = sum - top.reduce((s, [, v]) => s + v, 0);
  const parts = [...top, ...(rest > 0 ? [["Everything else", rest]] : [])].map(([name, v]) => ({ name, v, n: Math.floor((v / sum) * 100), over: ((v / sum) * 100) % 1 }));
  const spare = 100 - parts.reduce((s, p) => s + p.n, 0);
  [...parts].sort((a, b) => b.over - a.over).slice(0, spare).forEach((p) => p.n++);
  return parts;
});
const came = computed(() => d.value.flow.filter(([from]) => from.startsWith("in:") && !["in:Left from before", "in:Short", "in:Savings used", ...(d.value.past ? [] : ["in:White Gift"])].includes(from)).map(([from, , v]) => [from.slice(3), v]).sort((a, b) => b[1] - a[1]));
const FOR = { General: "For any church need", Mission: "For missions only", Benevolence: "For people in need", "White Gift": "For its projects only" };

const root = ref(null);
const go = (id) => root.value.querySelector("#" + id)?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
const parts = computed(() => PARTS.filter(([id]) => id === "fr-years" || (d.value && ({ "fr-flow": d.value.flow, "fr-together": together.value, "fr-decide": d.value.questions, "fr-close": d.value.checks }[id] ?? [1]).length)));
const together = computed(() => (d.value.past ? d.value.heat : [1]));
const PARTS = [["fr-insights", "Insights"], ["fr-flow", "Where it went"], ["fr-together", "Giving and spending"], ["fr-decide", "Decisions"], ["fr-years", "Compare years"], ["fr-close", "Year-end checklist"]];
</script>

<template>
  <div ref="root" class="fr">
    <header id="fr-top" class="fr-band fr-blue">
      <div>
        <div class="flex items-center gap-3.5 font-medium">
          <img :src="LOGO" alt="" width="60" height="60" class="h-[60px] w-[60px] flex-none rounded-full">
          <span>Jezreel Baptist Church Pasig<br>Finance Report{{ d ? `, ${period}` : "" }}</span>
        </div>
        <div v-if="choices.length > 1" class="flex flex-wrap gap-2" role="group" aria-label="Choose a year" :aria-busy="busy">
          <button v-for="y in choices" :key="y" type="button" class="fr-chip" :class="busy && y === year ? 'animate-pulse' : ''" :aria-pressed="y === (busy ? year : d?.year)" @click="pick(y)">{{ y }}</button>
        </div>
        <div v-if="error" class="rounded bg-white p-4 text-[#10243a]">The insights could not be loaded. {{ error.message }} <button class="fr-link" @click="refetch()">Try again</button></div>
        <div v-else-if="!shown" class="h-28 animate-pulse rounded bg-white/10" />
        <div v-if="d"><p class="fr-lead">{{ d.past ? "Were we okay?" : "Are we okay?" }}</p><h1>{{ d.verdict }}</h1></div>
        <h1 v-else-if="shown">The first month of the year is not finished yet</h1>
        <div v-if="d" class="fr-flow">
          <div>
            <div class="fr-ends"><div v-if="t.began !== null"><b>{{ peso(t.began) }}</b>We started with</div><div><b>{{ peso(t.received) }}</b>Came in</div></div>
            <div class="fr-strip" aria-hidden="true"><i v-if="t.began" :style="{ width: (t.began / room) * 100 + '%', background: '#9cc3ee' }" /><i class="bg-white" :style="t.began ? { flex: 1 } : { width: (t.received / room) * 100 + '%' }" /></div>
          </div>
          <div>
            <div class="fr-ends"><div><b>{{ peso(t.spent) }}</b>Was used</div><div><b>{{ peso(t.left ?? Math.abs(t.net)) }}</b>{{ t.left === null ? (t.net < 0 ? "More than came in" : "Left over from the year") : d.past ? "Was left" : "Is left" }}</div></div>
            <div class="fr-strip" aria-hidden="true"><i class="flex-1 bg-[#5b8fc9]" /><i v-if="(t.left ?? t.net) > 0" :style="{ width: ((t.began === null ? Math.max(0, t.net) : t.left) / room) * 100 + '%', background: '#ffe11a' }" /></div>
          </div>
          <p v-if="d.note">{{ d.note }}</p>
          <p v-if="t.new_gift">The White Gift collected in {{ d.year }}, {{ peso(t.new_gift) }}, is for next year and is not counted here.</p>
        </div>
        <div v-if="whole?.length">
          <h2 class="fr-sub mb-2">{{ whole.length }} years of giving and spending</h2>
          <CoinYears :rows="whole" :year="d?.year" @pick="pick" />
          <details class="mt-2">
            <summary class="!text-white">Show the figures of every year</summary>
            <div class="overflow-x-auto"><table class="fr-table">
              <thead><tr><th>Year</th><th>Collected</th><th>Of it, White Gift</th><th>Spent</th><th>Left over</th><th class="!text-left">From</th></tr></thead>
              <tbody><tr v-for="r in whole" :key="r.year"><td>{{ r.year }}</td><td v-for="k in ['collected', 'white_gift', 'spent', 'left']" :key="k">{{ peso(r[k]) }}</td><td class="!text-left">{{ r.source || "This system" }}</td></tr></tbody>
            </table></div>
            <p class="mt-2 text-white/80">The printed totals include mission donations and miscellaneous collections, so they can differ from the system's own records.</p>
          </details>
        </div>
      </div>
    </header>

    <nav class="fr-nav" aria-label="Parts of the report">
      <div><button v-for="[id, name] in parts" :key="id" type="button" @click="go(id)">{{ name }}</button></div>
    </nav>

    <template v-if="d">
      <section id="fr-insights" class="fr-band fr-pale">
        <div>
          <div><h2>What should we know?</h2>
            <p class="mt-3 flex flex-wrap gap-x-5 gap-y-1"><span v-for="[k, n] in tally" :key="k" class="inline-flex items-center gap-2"><i class="fr-dot" :class="TONES[k][1]" />{{ n }} {{ d.past && k === "watch" ? "of concern" : tone(k).toLowerCase() }}</span></p>
          </div>
          <div class="grid gap-x-10 gap-y-9 md:grid-cols-2 xl:grid-cols-3">
            <article v-for="i in d.insights" :key="i.key" class="fr-insight" :class="TONES[i.tone][1]">
              <span class="fr-tag">{{ tone(i.tone) }}</span>
              <div class="fr-big">{{ i.value }}</div>
              <h3 class="fr-h3">{{ i.title }}</h3>
              <p>{{ i.text }}</p>
              <p class="fr-mute text-sm">From {{ i.source.join(" and ") }}</p>
            </article>
          </div>
        </div>
      </section>

      <section v-if="d.flow.length" id="fr-flow" class="fr-band">
        <div>
          <h2>Where did it come from, and where did it go?</h2>
          <p class="fr-lead">{{ d.past ? "The lines of the printed report. What each fund had left is known only from 2026." : "Every peso goes into one of four funds, and each fund has its own use." }}</p>
          <MoneyFlow :links="d.flow" :total="(t.began || 0) + t.received + t.new_gift" />
          <div v-if="d.funds.length" class="grid gap-x-8 gap-y-7 sm:grid-cols-2 xl:grid-cols-4">
            <div v-for="f in d.funds" :key="f.fund" class="fr-fund">
              <svg viewBox="0 0 100 62" preserveAspectRatio="none" aria-hidden="true"><path d="M0 0H100L50 58Z" fill="#dbe7f5" stroke="#0a3f78" stroke-width="2" vector-effect="non-scaling-stroke" /></svg>
              <h3 class="fr-h3">{{ f.fund }}</h3>
              <div><div class="fr-big">{{ peso(f.balance) }}</div>Is left</div>
              <span class="fr-tag fr-sun">{{ FOR[f.fund] }}</span>
              <dl class="tabular-nums"><div v-if="f.beginning" class="fr-sum"><dt>Started with</dt><dd>{{ peso(f.beginning) }}</dd></div><div class="fr-sum"><dt>Received</dt><dd>{{ peso(f.collections) }}</dd></div><div class="fr-sum"><dt>Used</dt><dd>{{ peso(f.disbursements) }}</dd></div></dl>
            </div>
          </div>
        </div>
      </section>

      <section v-if="coins.length" class="fr-band fr-blue">
        <div>
          <h2>What did every ₱100 pay for?</h2>
          <div class="fr-coins">
            <div v-for="(c, i) in coins" :key="c.name" :class="i ? '' : 'fr-main'">
              <div class="fr-set" aria-hidden="true"><i v-for="k in c.n" :key="k" /></div>
              <b>₱{{ c.n }} {{ plain(c.name) }}</b><span class="text-white/80">{{ peso(c.v) }}</span>
            </div>
          </div>
        </div>
      </section>

      <section v-if="together.length" id="fr-together" class="fr-band">
        <div>
          <h2>{{ d.past ? "How did people give?" : "Does giving keep up with spending?" }}</h2>
          <div v-if="!d.past" class="grid gap-x-10 gap-y-6 md:grid-cols-2">
            <div><div class="fr-big">{{ peso(t.got_sunday) }}</div><h3 class="fr-h3">What the General Fund receives each Sunday</h3><p class="fr-mute">Tithes, offering, loose collection and Sunday School, on average.</p></div>
            <div><div class="fr-big">{{ peso(t.need_sunday) }}</div><h3 class="fr-h3">What the General Fund needs each Sunday</h3><p class="fr-mute">Allowances, rent, government payments, activities and other costs, on average.</p></div>
          </div>
          <div class="grid gap-x-12 gap-y-10" :class="d.dots.length ? 'xl:grid-cols-2' : ''">
            <div v-if="d.dots.length"><h3 class="fr-sub">Each month, given against spent</h3><p class="mb-3">A month on the line spent exactly what was given. White Gift is not counted.</p><MonthScatter :dots="d.dots" :year="d.year" /></div>
            <div><h3 class="fr-sub">Which months are high or low?</h3><p class="mb-3">Giving in the services only, without donations and White Gift.</p><GivingHeat :cells="d.heat" :season="d.season" /></div>
          </div>
          <div v-if="came.length"><h3 class="fr-sub mb-3">What makes up the giving</h3>
            <div v-for="([name, v], i) in came" :key="name" class="fr-row" :class="i ? '' : 'fr-hot'"><b>{{ plain(name) }}</b><span class="tabular-nums"><b>{{ peso(v) }}</b> <span class="fr-mute">({{ ((v / t.received) * 100).toFixed(1) }}%)</span></span><div><i :style="{ width: (v / came[0][1]) * 100 + '%' }" /></div></div>
          </div>
        </div>
      </section>

      <section v-if="d.plan" class="fr-band fr-sun">
        <div>
          <h2>What can we plan on for {{ d.plan.year }}?</h2>
          <p class="fr-lead">If the General Fund receives only what it did in {{ d.plan.low_year }}, {{ d.plan.gap < 0 ? `the same costs would leave us ${peso(-d.plan.gap)} short.` : `the same costs would still leave ${peso(d.plan.gap)}.` }}</p>
          <div class="grid gap-x-8 gap-y-6 sm:grid-cols-3">
            <div><div class="fr-big">{{ peso(d.plan.low) }}</div><h3 class="fr-h3">Safe giving to plan on</h3><p>The lowest of the last three years. The middle one is {{ peso(d.plan.usual) }}.</p></div>
            <div><div class="fr-big">{{ peso(d.plan.fixed) }}</div><h3 class="fr-h3">Already promised</h3><p>Allowances, rent, government payments and 13th month pay, at {{ d.year }} amounts.</p></div>
            <div><div class="fr-big">{{ peso(d.plan.room) }}</div><h3 class="fr-h3">Left for everything else</h3><p>These other costs took {{ peso(d.plan.other) }} in {{ d.year }}.</p></div>
          </div>
          <p>In {{ d.plan.year }}, {{ d.plan.five_sundays.map((m) => MONTHS[m - 1]).join(", ").replace(/, ([^,]*)$/, " and $1") }} have five Sundays, so allowances will be higher in those months.</p>
        </div>
      </section>

      <section v-if="d.questions.length" id="fr-decide" class="fr-band fr-blue">
        <div><h2>What should we decide?</h2><ol class="fr-steps grid gap-6"><li v-for="q in d.questions" :key="q.title"><div><b class="fr-ask">{{ q.title }}</b>{{ q.text }}</div></li></ol></div>
      </section>
    </template>

    <section id="fr-years" class="fr-band"><div><div><h2>How do the years compare?</h2><p class="fr-mute mt-2">Collections and disbursements from the system's own records. White Gift is shown on its own.</p></div><YearCompare :whole="whole || []" /></div></section>

    <template v-if="d">
      <section class="fr-band fr-pale"><div><div><h2>Do the reports agree?</h2><p class="fr-lead mt-3">The printed yearly reports, checked against what is recorded in this system.</p></div><ReportsAgree :rows="d.agreement" :chain="d.chain" /></div></section>
      <section v-if="d.checks.length" id="fr-close" class="fr-band"><div><h2>Is {{ d.year }} ready for its yearly report?</h2><YearClose :checks="d.checks" :year="d.year" /></div></section>
    </template>
  </div>
</template>
