// Song Tag colours. Class names are spelled out so Tailwind keeps them.
export const TAG_COLORS = ["rose", "amber", "emerald", "sky", "violet", "slate", "orange", "teal"];

const LIGHT = {
  rose: "bg-rose-50 text-rose-700 ring-1 ring-rose-200",
  amber: "bg-amber-50 text-amber-800 ring-1 ring-amber-200",
  emerald: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200",
  sky: "bg-sky-50 text-sky-700 ring-1 ring-sky-200",
  violet: "bg-violet-50 text-violet-700 ring-1 ring-violet-200",
  slate: "bg-slate-100 text-slate-700 ring-1 ring-slate-200",
  orange: "bg-orange-50 text-orange-700 ring-1 ring-orange-200",
  teal: "bg-teal-50 text-teal-700 ring-1 ring-teal-200",
};

const DARK = {
  rose: "bg-rose-500/20 text-rose-200",
  amber: "bg-amber-500/20 text-amber-200",
  emerald: "bg-emerald-500/20 text-emerald-200",
  sky: "bg-sky-500/20 text-sky-200",
  violet: "bg-violet-500/20 text-violet-200",
  slate: "bg-slate-500/20 text-slate-200",
  orange: "bg-orange-500/20 text-orange-200",
  teal: "bg-teal-500/20 text-teal-200",
};

// Solid swatches for the colour picker.
export const SWATCH = {
  rose: "bg-rose-500",
  amber: "bg-amber-500",
  emerald: "bg-emerald-500",
  sky: "bg-sky-500",
  violet: "bg-violet-500",
  slate: "bg-slate-500",
  orange: "bg-orange-500",
  teal: "bg-teal-500",
};

export function tagClass(color, dark = false) {
  return (dark ? DARK : LIGHT)[color] || (dark ? DARK.rose : LIGHT.rose);
}
