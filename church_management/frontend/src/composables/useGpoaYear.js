import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useQuery } from "@pinia/colada";
import { call } from "@/composables/useFrappeApi";

/** The year in a GPOA page's URL (`/gpoa/<page>/:year?`) and the years the
 * year switcher offers: every GPOA, plus this year and next. */
export function useGpoaYear(base) {
  const route = useRoute();
  const router = useRouter();
  const thisYear = new Date().getFullYear();
  const { data } = useQuery({
    key: ["gpoa-years"],
    query: () => call("church_management.api.gpoa.get_years"),
  });
  const year = computed({
    get: () => Number(route.params.year) || thisYear,
    set: (y) => router.replace(`${base}/${y}`),
  });
  const years = computed(() => {
    const s = new Set((data.value?.years || []).map((y) => y.year));
    s.add(thisYear);
    s.add(thisYear + 1);
    s.add(year.value);
    return [...s];
  });
  return { year, years };
}
