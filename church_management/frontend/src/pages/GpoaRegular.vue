<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";
import { useGpoaYear } from "@/composables/useGpoaYear";
import AppButton from "@/components/AppButton.vue";
import YearSwitcher from "@/components/YearSwitcher.vue";
import RegularTab from "@/components/gpoa/RegularTab.vue";
import WorshipServicesSheet from "@/components/WorshipServicesSheet.vue";

/** GPOA › Regular Activities: the activities departments repeat through the
 * year (weekly fellowship, monthly birthdays, quarterly huddles…). */
const router = useRouter();
const { year, years } = useGpoaYear("/gpoa/regular");
const { data, isPending, error, refetch } = useQuery({
  key: () => ["gpoa", year.value],
  query: () => call("church_management.api.gpoa.get_gpoa", { year: year.value }),
});
const services = ref(false);
</script>

<template>
  <div class="px-4 sm:px-6 py-4 sm:py-6 max-w-6xl mx-auto w-full">
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
      <div class="min-w-0">
        <h1 class="text-xl sm:text-2xl font-bold text-gray-900">Regular Activities</h1>
        <p class="text-xs sm:text-sm text-gray-500 mt-0.5">GPOA {{ year }} · what each department does on a repeating schedule</p>
      </div>
      <div class="flex items-center gap-2 flex-wrap">
        <AppButton size="sm" variant="secondary" @click="services = true">Worship services</AppButton>
        <AppButton size="sm" variant="secondary" @click="router.push('/calendar')">Calendar</AppButton>
        <YearSwitcher v-model="year" :years="years" />
      </div>
    </div>

    <div v-if="isPending" class="h-64 bg-white rounded-2xl border border-gray-100 animate-pulse" />
    <div v-else-if="error" class="p-4 bg-red-50 text-red-700 rounded-xl text-sm">{{ error.message }}</div>
    <div v-else-if="!data.exists" class="p-8 bg-white rounded-2xl border border-gray-200 text-center">
      <p class="text-gray-700 font-semibold">No GPOA for {{ year }} yet.</p>
      <p class="text-sm text-gray-500 mt-1">Start the year's GPOA first; last year's regular activities are copied into it.</p>
      <AppButton class="mt-4" @click="router.push(`/gpoa/${year}`)">Open GPOA {{ year }}</AppButton>
    </div>
    <template v-else>
      <p v-if="data.my_departments" class="mb-3 text-xs text-gray-500">You plan for {{ data.my_departments.join(", ") }}. Other departments are shown read-only.</p>
      <RegularTab :data="data" @changed="refetch" />
    </template>

    <WorshipServicesSheet v-if="services" @close="services = false" @saved="refetch" />
  </div>
</template>
