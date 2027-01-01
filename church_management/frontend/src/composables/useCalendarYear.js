import { usePersistedRef } from "@/composables/usePersistedRef";

/** The year shown on the signed-in church calendar, shared with the menu so
 * "Download Excel" there downloads the year being looked at. */
export const calendarYear = usePersistedRef("cm-cal-year", new Date().getFullYear(), "session");

export const excelUrl = (year) => `/api/method/church_management.api.calendar_export.export_calendar?year=${year}`;
