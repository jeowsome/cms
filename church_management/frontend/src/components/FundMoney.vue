<script setup>
import CurrencyDisplay from "@/components/CurrencyDisplay.vue";

/** What each fund can still give out (api/disbursement.get_fund_money). */
defineProps({ money: { type: Object, required: true } });
</script>

<template>
  <section class="mb-5 bg-white rounded-2xl border border-gray-100 p-4" aria-label="Available to disburse">
    <div class="flex flex-wrap items-baseline justify-between gap-x-3 mb-3">
      <h2 class="text-sm font-bold text-gray-800">Available to disburse</h2>
      <p class="text-xs text-gray-500">{{ money.year }} up to {{ money.month }}</p>
    </div>
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-3">
      <div v-for="f in money.funds" :key="f.fund" class="rounded-xl p-3" :class="f.left < 0 ? 'bg-red-50' : 'bg-gray-50/70'">
        <p class="text-[11px] text-gray-500 uppercase tracking-wide font-medium">{{ f.fund }}</p>
        <CurrencyDisplay :value="f.left" size="lg" colored />
        <dl class="mt-1.5 text-xs text-gray-500 space-y-0.5">
          <div class="flex justify-between"><dt>In the fund</dt><dd><CurrencyDisplay :value="f.in_fund" size="xs" /></dd></div>
          <div class="flex justify-between"><dt>Not claimed yet</dt><dd><CurrencyDisplay :value="f.promised" size="xs" /></dd></div>
        </dl>
        <p v-if="f.left < 0" class="mt-1.5 text-xs font-semibold text-red-700">More is planned than this fund has.</p>
      </div>
    </div>
  </section>
</template>
