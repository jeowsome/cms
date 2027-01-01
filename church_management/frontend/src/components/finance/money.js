const whole = new Intl.NumberFormat("en-PH", { style: "currency", currency: "PHP", maximumFractionDigits: 0 });
export const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const peso = (v) => (v === null || v === undefined ? "–" : whole.format(Math.round(v) || 0).replace("-", "−"));
export const short = (v) => (v === 0 ? "0" : `${v < 0 ? "−" : ""}${Math.abs(v) >= 1e6 ? +(Math.abs(v) / 1e6).toFixed(2) + "M" : Math.abs(v) >= 1000 ? Math.round(Math.abs(v) / 1000) + "K" : Math.abs(v)}`);
// The records' names, as people say them
const PLAIN = {
  Allowance: "Worker allowances", "13th Month": "13th month pay", "Special Event": "Special events", "Regular Activity": "Regular activities",
  "Love Gift": "Love gifts", "Professional Fees": "Professional fees", "Student Allowance": "Student allowance", "Kitchen Supplies": "Kitchen supplies",
  "Mission Support": "Mission support", "White Gift Project": "White Gift projects", Loose: "Loose collection", "Department Donations": "Mission donations",
  Short: "Short", Left: "Left at the end",
};
export const plain = (name) => PLAIN[name] || name;
