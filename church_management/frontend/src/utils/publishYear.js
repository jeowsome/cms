import { call } from "@/composables/useFrappeApi";

/**
 * Publish (or withdraw) one GPOA year on jbc-pasig.com, after asking.
 * `gpoa` is the get_gpoa() answer for that year. Resolves to false when the
 * user changes their mind; other years are never touched.
 */
export async function setYearPublished(gpoa, on) {
  const { year, public: pub } = gpoa;
  const conflicts = gpoa.activities.filter((a) => a.conflicts?.length).length;
  const msg = on
    ? `Publish ${year} on jbc-pasig.com?\n\n“Church Events ${year}” appears there with ${pub.shown} activities: title, department, date, time and place only, never budgets, van or notes.` +
      (pub.proposed ? `\n${pub.proposed} of them are still proposed and are marked “Tentative”.` : "") +
      (pub.undated ? `\n${pub.undated} with no date yet stay hidden from the public until they have one.` : "") +
      `\n\nEveryone with an account can then also read their full details. Other years are not affected.` +
      (conflicts ? `\n\n⚠ ${conflicts} activities still have conflicts.` : "")
    : `Unpublish ${year}? “Church Events ${year}” is removed from jbc-pasig.com and only planners will see its activities. Other years are not affected.`;
  if (!confirm(msg)) return false;
  await call("church_management.api.gpoa.set_published", { name: gpoa.gpoa.name, published: on ? 1 : 0 });
  return true;
}
